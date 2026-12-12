"""Aggregation der Per-Entry-KO-Records für A30 (Plan §1.2/§1.3).

Eingabe sind Records im Schema aus ``ko_measure.measure_entries``
(benötigt werden ``ticker``, ``timeframe``, ``direction``, ``leverage``,
``ko``, ``censored``, ``bars_to_ko`` und ``elapsed_min``). Ausgegeben
werden Summary-Zeilen je Gruppe als Dicts in fester Feldreihenfolge,
deterministisch sortiert:

- Primär (``summarize_primary``): Hebel × Zeitrahmen × Richtung,
  Ticker gepoolt (24 Gruppen im Vollbestand).
- Je Ticker (``summarize_by_ticker``): zusätzlich nach Ticker getrennt
  (216 Gruppen im Vollbestand).
- Gepoolt über Zeitrahmen (``summarize_pooled_bars``): Hebel × Richtung
  (8 Gruppen im Vollbestand), ausschließlich mit Kerzen-Lagewerten;
  die ``elapsed_min_*``-Felder sind ``None``, weil Minuten über
  Zeitrahmen nicht mischbar sind.

Je Gruppe: ``n_einstiege``/``n_ko``/``n_censored``, ``ko_share`` und
``censored_share`` sowie die Anteile ``anteil_ko_le_1``/``_5``/``_20``/
``_60`` mit Nenner ``n_einstiege``. Die Lagewerte (Mittel, Median,
p10/p25/p75/p90, lineare Interpolation) werden nur aus den KO-Fällen
gebildet — für ``bars_to_ko`` und für ``elapsed_min`` aus derselben
KO-Teilmenge — und sind bei ``n_ko = 0`` allesamt ``None`` (nicht 0).
"""

import math


THRESHOLDS = (1, 5, 20, 60)

_COUNTS_AND_SHARES_FIELDS = (
    "n_einstiege",
    "n_ko",
    "n_censored",
    "ko_share",
    "censored_share",
    "anteil_ko_le_1",
    "anteil_ko_le_5",
    "anteil_ko_le_20",
    "anteil_ko_le_60",
)
_BARS_LAGE_FIELDS = (
    "bars_to_ko_mean",
    "bars_to_ko_median",
    "bars_to_ko_p10",
    "bars_to_ko_p25",
    "bars_to_ko_p75",
    "bars_to_ko_p90",
)
_ELAPSED_LAGE_FIELDS = (
    "elapsed_min_mean",
    "elapsed_min_median",
    "elapsed_min_p10",
    "elapsed_min_p25",
    "elapsed_min_p75",
    "elapsed_min_p90",
)

PRIMARY_FIELDS = (
    ("leverage", "timeframe", "direction")
    + _COUNTS_AND_SHARES_FIELDS
    + _BARS_LAGE_FIELDS
    + _ELAPSED_LAGE_FIELDS
)
BY_TICKER_FIELDS = (
    ("ticker", "timeframe", "direction", "leverage")
    + _COUNTS_AND_SHARES_FIELDS
    + _BARS_LAGE_FIELDS
    + _ELAPSED_LAGE_FIELDS
)
POOLED_BARS_FIELDS = (
    ("leverage", "direction")
    + _COUNTS_AND_SHARES_FIELDS
    + _BARS_LAGE_FIELDS
    + _ELAPSED_LAGE_FIELDS
)

# Deterministische Sortierung: Zeitrahmen nach Minuten aufsteigend,
# Richtung long vor short (wie in der Per-Entry-Reihenfolge aus P2).
_TIMEFRAME_ORDER = {"5Min": 0, "15Min": 1, "1Hour": 2}
_DIRECTION_ORDER = {"long": 0, "short": 1}


def _percentile(sorted_values, percent):
    """Perzentil mit linearer Interpolation (wie ``numpy.percentile(linear)``)."""
    count = len(sorted_values)
    if count == 1:
        return float(sorted_values[0])
    rank = percent / 100 * (count - 1)
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return float(sorted_values[int(rank)])
    fraction = rank - lower
    return float(
        sorted_values[lower] * (1 - fraction)
        + sorted_values[upper] * fraction
    )


def _lagewerte(values):
    """Mittel/Median/p10/p25/p75/p90 einer Werteliste; leer -> alles None."""
    if not values:
        return {
            "mean": None,
            "median": None,
            "p10": None,
            "p25": None,
            "p75": None,
            "p90": None,
        }
    ordered = sorted(values)
    return {
        "mean": sum(ordered) / len(ordered),
        "median": _percentile(ordered, 50),
        "p10": _percentile(ordered, 10),
        "p25": _percentile(ordered, 25),
        "p75": _percentile(ordered, 75),
        "p90": _percentile(ordered, 90),
    }


def _sort_component(field, value):
    if field == "timeframe":
        return (_TIMEFRAME_ORDER.get(value, len(_TIMEFRAME_ORDER)), str(value))
    if field == "direction":
        return (_DIRECTION_ORDER.get(value, len(_DIRECTION_ORDER)), str(value))
    if field == "leverage":
        return (float(value),)
    return (str(value),)


def _summarize_group(group, include_minutes):
    n_einstiege = len(group)
    ko_records = [record for record in group if record["ko"]]
    n_ko = len(ko_records)
    n_censored = sum(
        1
        for record in group
        if record.get("censored", not record["ko"])
    )

    bars_values = [float(record["bars_to_ko"]) for record in ko_records]
    bars_lage = _lagewerte(bars_values)
    if include_minutes:
        elapsed_lage = _lagewerte(
            [float(record["elapsed_min"]) for record in ko_records]
        )
    else:
        elapsed_lage = _lagewerte([])

    row = {
        "n_einstiege": n_einstiege,
        "n_ko": n_ko,
        "n_censored": n_censored,
        "ko_share": n_ko / n_einstiege,
        "censored_share": n_censored / n_einstiege,
    }
    for threshold in THRESHOLDS:
        row[f"anteil_ko_le_{threshold}"] = (
            sum(1 for value in bars_values if value <= threshold)
            / n_einstiege
        )
    for field in _BARS_LAGE_FIELDS:
        row[field] = bars_lage[field.removeprefix("bars_to_ko_")]
    for field in _ELAPSED_LAGE_FIELDS:
        row[field] = elapsed_lage[field.removeprefix("elapsed_min_")]
    return row


def _summarize(records, group_fields, include_minutes):
    groups = {}
    for record in records:
        key = tuple(record[field] for field in group_fields)
        groups.setdefault(key, []).append(record)

    def sort_key(key):
        return tuple(
            _sort_component(field, value)
            for field, value in zip(group_fields, key)
        )

    rows = []
    for key in sorted(groups, key=sort_key):
        row = dict(zip(group_fields, key))
        row.update(_summarize_group(groups[key], include_minutes))
        rows.append(row)
    return rows


def summarize_primary(records):
    """Summary Hebel × Zeitrahmen × Richtung, Ticker gepoolt (§1.3 primär)."""
    return _summarize(
        records, ("leverage", "timeframe", "direction"), include_minutes=True
    )


def summarize_by_ticker(records):
    """Summary je Ticker: Hebel × Zeitrahmen × Richtung × Ticker (§1.3 sekundär)."""
    return _summarize(
        records,
        ("ticker", "timeframe", "direction", "leverage"),
        include_minutes=True,
    )


def summarize_pooled_bars(records):
    """Summary Hebel × Richtung über alle Zeitrahmen (§1.3 gepoolt).

    Nur Kerzen-Kennzahlen: die ``elapsed_min_*``-Felder sind ``None``.
    """
    return _summarize(
        records, ("leverage", "direction"), include_minutes=False
    )
