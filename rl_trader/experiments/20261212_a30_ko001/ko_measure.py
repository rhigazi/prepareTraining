"""Reine KO-Messfunktion für A30 (Plan §1.2), ohne Dateizugriff.

Konventionen: Einstieg zum Open der Einstiegskerze ``i``, Barriere mit
Abstand ``1/Hebel`` (inklusiv), erste bruchende Kerze ``j >= i``,
``bars_to_ko = j - i + 1``, ``elapsed_min`` als Kalenderzeit
``(t_j - t_i) in Minuten + timeframe_minutes`` und
``elapsed_trading_min = bars_to_ko * timeframe_minutes``.

Zeitstempel ``t`` dürfen numerisch (als Minuten, z. B. ``0, 15, 30``),
``datetime``-ähnlich (z. B. ``pandas.Timestamp``) oder als ISO-Strings
vorliegen; für die Records werden die Originalwerte übernommen.
"""

import numbers
from datetime import datetime


LEVERAGES = (20, 30, 40, 50)
DIRECTIONS = ("long", "short")
TIMEFRAME_MINUTES = {"5Min": 5, "15Min": 15, "1Hour": 60}
PER_ENTRY_FIELDS = (
    "ticker",
    "timeframe",
    "entry_idx",
    "entry_time",
    "entry_open",
    "direction",
    "leverage",
    "barrier_price",
    "ko",
    "censored",
    "ko_idx",
    "ko_time",
    "bars_to_ko",
    "elapsed_min",
    "elapsed_trading_min",
    "obs_bars",
    "obs_elapsed_min",
    "obs_trading_min",
)


def barrier_price(entry, leverage, direction):
    """Preisbarriere für einen Einstiegspreis (Plan §1.2, inklusiv)."""
    if direction not in DIRECTIONS:
        raise ValueError(
            f"Unbekannte Richtung {direction!r}; erlaubt: long, short"
        )
    if leverage <= 0:
        raise ValueError(f"Hebel muss positiv sein, nicht {leverage!r}")
    entry_value = float(entry)
    if direction == "long":
        return entry_value * (1 - 1 / leverage)
    return entry_value * (1 + 1 / leverage)


def _timeframe_minutes(timeframe):
    if isinstance(timeframe, str):
        try:
            return TIMEFRAME_MINUTES[timeframe]
        except KeyError:
            raise ValueError(
                f"Unbekannter Zeitrahmen {timeframe!r}; erlaubt: "
                + ", ".join(TIMEFRAME_MINUTES)
            ) from None
    if isinstance(timeframe, numbers.Real) and not isinstance(timeframe, bool):
        if timeframe <= 0:
            raise ValueError(
                f"Zeitrahmen in Minuten muss positiv sein, nicht {timeframe!r}"
            )
        return timeframe
    raise ValueError(f"Unbekannter Zeitrahmen {timeframe!r}")


def _parse_timestamp_string(value):
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


def _minutes_between(start, end):
    if isinstance(start, str) or isinstance(end, str):
        if isinstance(start, str):
            start = _parse_timestamp_string(start)
        if isinstance(end, str):
            end = _parse_timestamp_string(end)
    delta = end - start
    total_seconds = getattr(delta, "total_seconds", None)
    if callable(total_seconds):
        return total_seconds() / 60.0
    if str(getattr(delta, "dtype", "")).startswith("timedelta64"):
        nanoseconds = int(delta.astype("timedelta64[ns]").astype("int64"))
        return nanoseconds / 60_000_000_000
    if isinstance(delta, numbers.Real) and not isinstance(delta, bool):
        return float(delta)
    raise TypeError(
        f"Zeitstempel-Differenz nicht in Minuten bestimmbar: {start!r}, {end!r}"
    )


def _minute_coordinates(timestamps):
    if not timestamps:
        return []
    first = timestamps[0]
    return [
        0.0 if index == 0 else _minutes_between(first, value)
        for index, value in enumerate(timestamps)
    ]


def _clean_minutes(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _first_breaking_bar(start_idx, values, barrier, direction):
    if direction == "long":
        for idx in range(start_idx, len(values)):
            if values[idx] <= barrier:
                return idx
    else:
        for idx in range(start_idx, len(values)):
            if values[idx] >= barrier:
                return idx
    return None


def measure_entries(t, o, h, l, timeframe, ticker=""):
    """Per-Entry-Records nach Schema §1.2 (reine Funktion, kein Dateizugriff).

    Je Bar entstehen 8 Records (Hebel 20/30/40/50 × long/short), sortiert
    nach ``entry_idx``, long vor short und Hebel aufsteigend. ``obs_*``
    beschreibt die Beobachtungslänge bis zur letzten Bar und wird für KO-
    wie für zensierte Records gefüllt; bei Zensur sind ``ko_idx``,
    ``ko_time`` und die ``*_to_ko``/``elapsed_*``-Werte ``None``.
    """
    timestamps = list(t)
    opens = [float(value) for value in o]
    highs = [float(value) for value in h]
    lows = [float(value) for value in l]
    if not (len(timestamps) == len(opens) == len(highs) == len(lows)):
        raise ValueError(
            "t, o, h und l müssen gleich lang sein: "
            f"{len(timestamps)}, {len(opens)}, {len(highs)}, {len(lows)}"
        )

    minutes = _timeframe_minutes(timeframe)
    coordinates = _minute_coordinates(timestamps)
    n_bars = len(timestamps)
    records = []

    for entry_idx in range(n_bars):
        entry = opens[entry_idx]
        obs_bars = n_bars - entry_idx
        obs_elapsed_min = _clean_minutes(
            coordinates[-1] - coordinates[entry_idx] + minutes
        )
        obs_trading_min = _clean_minutes(obs_bars * minutes)
        for direction in DIRECTIONS:
            values = lows if direction == "long" else highs
            for leverage in LEVERAGES:
                barrier = barrier_price(entry, leverage, direction)
                ko_idx = _first_breaking_bar(entry_idx, values, barrier, direction)
                if ko_idx is None:
                    bars_to_ko = None
                    elapsed_min = None
                    elapsed_trading_min = None
                    ko_time = None
                else:
                    bars_to_ko = ko_idx - entry_idx + 1
                    elapsed_min = _clean_minutes(
                        coordinates[ko_idx] - coordinates[entry_idx] + minutes
                    )
                    elapsed_trading_min = _clean_minutes(bars_to_ko * minutes)
                    ko_time = timestamps[ko_idx]
                records.append(
                    {
                        "ticker": ticker,
                        "timeframe": timeframe,
                        "entry_idx": entry_idx,
                        "entry_time": timestamps[entry_idx],
                        "entry_open": entry,
                        "direction": direction,
                        "leverage": leverage,
                        "barrier_price": barrier,
                        "ko": ko_idx is not None,
                        "censored": ko_idx is None,
                        "ko_idx": ko_idx,
                        "ko_time": ko_time,
                        "bars_to_ko": bars_to_ko,
                        "elapsed_min": elapsed_min,
                        "elapsed_trading_min": elapsed_trading_min,
                        "obs_bars": obs_bars,
                        "obs_elapsed_min": obs_elapsed_min,
                        "obs_trading_min": obs_trading_min,
                    }
                )
    return records
