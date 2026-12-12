"""Fail-closed profile, coverage, split and isolated feature-data helpers for A28."""

from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence


EXPERIMENT_DIR = Path(__file__).resolve().parent
SCHEMA_SNAPSHOT_PATH = EXPERIMENT_DIR / "profile_schema_snapshot.json"
INVENTORY_METADATA_PATH = EXPERIMENT_DIR / "inventory_metadata.json"
RAW_REQUIRED_COLUMNS = ("t", "o", "h", "l", "c", "v")
TIMEFRAMES = ("1Hour", "15Min")


class ProfileDataError(ValueError):
    """Unvollständige oder ungültige Profil-/Datenzuordnung."""


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ProfileDataError(f"Metadaten konnten nicht gelesen werden: {path}") from error
    if not isinstance(value, dict):
        raise ProfileDataError(f"Metadaten müssen ein JSON-Objekt sein: {path}")
    return value


_PROFILE_SCHEMA = _read_json(SCHEMA_SNAPSHOT_PATH)
PROFILE_ALIASES = dict(_PROFILE_SCHEMA["aliases"])
PROFILE_COMBINATIONS = {
    name: tuple(profiles)
    for name, profiles in _PROFILE_SCHEMA["combinations"].items()
}
PROFILE_FEATURES = {
    name: tuple(details["feature_list"])
    for name, details in _PROFILE_SCHEMA["profiles"].items()
}
PROFILE_NAMES = tuple(PROFILE_FEATURES)
PROFILE_COVERAGE_NAMES = (*PROFILE_ALIASES, *PROFILE_COMBINATIONS)
PROFILE_ALIAS_BY_NAME = {
    profile: alias for alias, profile in PROFILE_ALIASES.items()
}
INVENTORY_TICKERS = tuple(_read_json(INVENTORY_METADATA_PATH)["tickers"])
INVENTORY_TIMEFRAMES = tuple(_read_json(INVENTORY_METADATA_PATH)["timeframes"])


@dataclass(frozen=True)
class TimelineSplit:
    """Halboffene, positionsbasierte chronologische Grenzen."""

    timestamps: tuple[Any, ...]
    train: tuple[int, ...]
    val: tuple[int, ...]
    test: tuple[int, ...]
    metadata: Mapping[str, Any]


@dataclass(frozen=True)
class SplitPlan:
    ticker: str
    timeframe: str
    split: str
    indices: tuple[int, ...]
    metadata: Mapping[str, Any]


def resolve_profiles(profiles: str | Sequence[str]) -> tuple[str, ...]:
    """Löst Config-Aliasse und all_3 zu den kanonischen Modellprofilen auf."""
    requested = [profiles] if isinstance(profiles, str) else list(profiles)
    if not requested:
        raise ProfileDataError("Mindestens ein Profil muss angegeben werden.")

    resolved: list[str] = []
    for item in requested:
        if not isinstance(item, str):
            raise ProfileDataError("Profilnamen müssen Textwerte sein.")
        if item in PROFILE_ALIASES:
            values = (PROFILE_ALIASES[item],)
        elif item in PROFILE_COMBINATIONS:
            values = PROFILE_COMBINATIONS[item]
        elif item in PROFILE_FEATURES:
            values = (item,)
        else:
            raise ProfileDataError(f"Unbekanntes Profil: {item}")
        for value in values:
            if value not in resolved:
                resolved.append(value)
    return tuple(resolved)


def _profile_name(profile: str) -> str:
    resolved = resolve_profiles(profile)
    if len(resolved) != 1:
        raise ProfileDataError(
            "Für Einzelprofilvalidierung muss ein einzelnes Modellprofil "
            "statt einer Kombination angegeben werden."
        )
    return resolved[0]


def _column_names(columns: Any) -> set[str]:
    if hasattr(columns, "columns"):
        columns = columns.columns
    if isinstance(columns, Mapping):
        return {str(name) for name in columns}
    try:
        return {str(name) for name in columns}
    except TypeError as error:
        raise ProfileDataError("Feature-Spalten konnten nicht ermittelt werden.") from error


def validate_profile_features(
    profile: str,
    columns: Any,
    *,
    source_available: bool = True,
) -> None:
    """Lehnt fehlende Quellen und Pflichtfeatures vor Signalerzeugung ab."""
    canonical = _profile_name(profile)
    if source_available is not True:
        raise ProfileDataError(
            f"Profilquelle für {canonical} fehlt oder ist nicht als verfügbar bestätigt."
        )
    missing = [name for name in PROFILE_FEATURES[canonical] if name not in _column_names(columns)]
    if missing:
        raise ProfileDataError(
            f"Pflichtfeatures für {canonical} fehlen: {', '.join(missing)}"
        )


def validate_profile_frames(
    profiles: str | Sequence[str],
    frames: Mapping[str, Any],
) -> None:
    """Prüft für jedes ausgewählte Profil eine vollständige Feature-Quelle."""
    resolved = resolve_profiles(profiles)
    for profile in resolved:
        if profile not in frames:
            raise ProfileDataError(
                f"Feature-Quelle für erforderliches Profil {profile} fehlt."
            )
        validate_profile_features(profile, frames[profile])


def _timestamp_value(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def split_timeline(
    timestamps: Sequence[Any],
    train_fraction: float = 0.70,
    val_fraction: float = 0.15,
) -> TimelineSplit:
    """Teilt streng aufsteigende Zeitpunkte in disjunkte, zusammenhängende Bereiche."""
    if (
        isinstance(train_fraction, bool)
        or isinstance(val_fraction, bool)
        or not isinstance(train_fraction, (int, float))
        or not isinstance(val_fraction, (int, float))
        or not math.isfinite(train_fraction)
        or not math.isfinite(val_fraction)
        or train_fraction <= 0
        or val_fraction <= 0
        or train_fraction + val_fraction >= 1
    ):
        raise ProfileDataError("Split-Anteile müssen positiv sein und zusammen unter 1 liegen.")

    values = tuple(timestamps)
    if len(values) < 3:
        raise ProfileDataError("Für Train/Val/Test werden mindestens drei Zeitpunkte benötigt.")
    _validate_time_order(values, "Zeitreihen")

    train_end = int(len(values) * train_fraction)
    val_end = int(len(values) * (train_fraction + val_fraction))
    if train_end < 1 or val_end <= train_end or val_end >= len(values):
        raise ProfileDataError(
            "Zeitreihe ist zu kurz, um nichtleere Train/Val/Test-Splits zu bilden."
        )

    train = tuple(range(0, train_end))
    val = tuple(range(train_end, val_end))
    test = tuple(range(val_end, len(values)))
    validate_disjoint_splits({"train": train, "val": val, "test": test})
    metadata = {
        "fractions": {
            "train": float(train_fraction),
            "val": float(val_fraction),
            "test": float(1.0 - train_fraction - val_fraction),
        },
        "counts": {"train": len(train), "val": len(val), "test": len(test)},
        "boundaries": {
            "train": {"start": _timestamp_value(values[0]),
                      "end": _timestamp_value(values[train_end - 1])},
            "val": {"start": _timestamp_value(values[train_end]),
                    "end": _timestamp_value(values[val_end - 1])},
            "test": {"start": _timestamp_value(values[val_end]),
                     "end": _timestamp_value(values[-1])},
        },
        "interval_convention": "half_open_index_ranges",
    }
    return TimelineSplit(values, train, val, test, metadata)


def _validate_time_order(values: Sequence[Any], label: str) -> None:
    try:
        if any(not values[index - 1] < values[index] for index in range(1, len(values))):
            raise ProfileDataError(f"{label}: Zeitpunkte müssen eindeutig und streng aufsteigend sein.")
    except TypeError as error:
        raise ProfileDataError(f"{label} Zeitpunkte müssen vergleichbar und geordnet sein.") from error


def validate_disjoint_splits(
    splits: Mapping[str, Sequence[Any]],
) -> None:
    """Validiert einen vollständigen, eindeutigen und chronologisch geordneten Split."""
    if set(splits) != {"train", "val", "test"}:
        raise ProfileDataError("Es müssen genau train, val und test vorliegen.")
    flattened = [item for name in ("train", "val", "test") for item in splits[name]]
    if any(not splits[name] for name in ("train", "val", "test")):
        raise ProfileDataError("Train, Val und Test dürfen nicht leer sein.")
    if len(flattened) != len(set(flattened)):
        raise ProfileDataError("Splits enthalten doppelte oder überlappende Zuordnungen.")
    if flattened != sorted(flattened):
        raise ProfileDataError("Splits sind nicht chronologisch geordnet.")


def build_split_plans(
    timelines: Mapping[tuple[str, str], Sequence[Any]],
    *,
    holdout_tickers: Sequence[str],
    train_fraction: float = 0.70,
    val_fraction: float = 0.15,
) -> dict[tuple[str, str], SplitPlan]:
    """Erstellt zeitliche Splits; Holdout-Ticker erhalten ausschließlich OOT-Zuordnung."""
    holdouts = set(holdout_tickers)
    if (
        len(holdouts) < 2
        or "AAPL" not in holdouts
        or any(not isinstance(ticker, str) or not ticker for ticker in holdouts)
    ):
        raise ProfileDataError("Holdout muss AAPL plus mindestens einen weiteren Ticker enthalten.")
    plans: dict[tuple[str, str], SplitPlan] = {}
    seen_tickers: set[str] = set()
    for key, times in timelines.items():
        if (
            not isinstance(key, tuple)
            or len(key) != 2
            or not all(isinstance(value, str) and value for value in key)
        ):
            raise ProfileDataError("Zeitreihen-Schlüssel müssen (ticker, timeframe) sein.")
        ticker, timeframe = key
        seen_tickers.add(ticker)
        if timeframe not in TIMEFRAMES:
            raise ProfileDataError(f"Nicht unterstützte Zeiteinheit: {timeframe}")
        values = tuple(times)
        if ticker in holdouts:
            if not values:
                raise ProfileDataError(f"Holdout-Zeitreihe für {ticker}/{timeframe} ist leer.")
            _validate_time_order(values, f"Holdout {ticker}/{timeframe}")
            plans[key] = SplitPlan(
                ticker,
                timeframe,
                "holdout",
                tuple(range(len(values))),
                {
                    "role": "out_of_ticker_holdout",
                    "count": len(values),
                    "start": _timestamp_value(values[0]),
                    "end": _timestamp_value(values[-1]),
                    "excluded_from_training": True,
                },
            )
            continue

        split = split_timeline(values, train_fraction, val_fraction)
        plans[key] = SplitPlan(
            ticker,
            timeframe,
            "chronological",
            tuple(range(len(values))),
            {
                **split.metadata,
                "indices": {
                    "train": [split.train[0], split.train[-1] + 1],
                    "val": [split.val[0], split.val[-1] + 1],
                    "test": [split.test[0], split.test[-1] + 1],
                },
            },
        )
    missing_holdouts = sorted(holdouts - seen_tickers)
    if missing_holdouts:
        raise ProfileDataError(
            "Holdout-Zeitreihen fehlen für: " + ", ".join(missing_holdouts)
        )
    return plans


def training_tickers(split_plans: Mapping[tuple[str, str], SplitPlan]) -> set[str]:
    """Gibt ausschließlich Ticker mit zeitlichen Train/Val/Test-Zuordnungen zurück."""
    return {
        plan.ticker
        for plan in split_plans.values()
        if plan.split == "chronological"
    }


def build_coverage_matrix(
    records: Iterable[Mapping[str, Any]],
    *,
    tickers: Sequence[str] = INVENTORY_TICKERS,
    timeframes: Sequence[str] = TIMEFRAMES,
) -> dict[str, dict[str, dict[str, bool]]]:
    """Erzeugt eine vollständige boolesche Matrix; fehlende Tupel bleiben unavailable."""
    ticker_set = set(tickers)
    timeframe_set = set(timeframes)
    matrix = {
        ticker: {
            timeframe: {profile: False for profile in PROFILE_COVERAGE_NAMES}
            for timeframe in timeframes
        }
        for ticker in tickers
    }
    seen: set[tuple[str, str, str]] = set()
    for record in records:
        try:
            ticker = record["ticker"]
            timeframe = record["timeframe"]
            profile_input = record["profile"]
            available = record["available"]
        except (KeyError, TypeError) as error:
            raise ProfileDataError("Coverage-Eintrag ist unvollständig.") from error
        if ticker not in ticker_set:
            raise ProfileDataError(f"Ticker außerhalb der Coverage-Matrix: {ticker}")
        if timeframe not in timeframe_set:
            raise ProfileDataError(f"Zeiteinheit außerhalb der Coverage-Matrix: {timeframe}")
        if not isinstance(available, bool):
            raise ProfileDataError("Coverage-Feld available muss boolesch sein.")
        if profile_input in PROFILE_COMBINATIONS:
            raise ProfileDataError(
                f"Coverage für {profile_input} muss je Profilabhängigkeit belegt werden."
            )
        for profile in resolve_profiles(profile_input):
            key = (ticker, timeframe, profile)
            if key in seen:
                raise ProfileDataError(f"Doppelter Coverage-Eintrag: {key}")
            seen.add(key)
            matrix[ticker][timeframe][PROFILE_ALIAS_BY_NAME[profile]] = available
    for ticker in tickers:
        for timeframe in timeframes:
            matrix[ticker][timeframe]["all_3"] = all(
                matrix[ticker][timeframe][alias] is True
                for alias in PROFILE_ALIASES
            )
    return matrix


def inventory_coverage_matrix() -> dict[str, dict[str, dict[str, bool]]]:
    """Gibt nur inventarisierte, derzeit explizit unbestätigte Abdeckung zurück."""
    return build_coverage_matrix(
        (),
        tickers=INVENTORY_TICKERS,
        timeframes=INVENTORY_TIMEFRAMES,
    )


def _is_fully_covered(
    matrix: Mapping[str, Any],
    ticker: str,
    profiles: Sequence[str],
    timeframes: Sequence[str],
) -> bool:
    try:
        return all(
            matrix[ticker][timeframe][PROFILE_ALIAS_BY_NAME[profile]] is True
            for timeframe in timeframes
            for profile in profiles
        )
    except (KeyError, TypeError):
        return False


def select_oot_tickers(
    coverage: Mapping[str, Any],
    required_profiles: str | Sequence[str],
    required_timeframes: Sequence[str],
) -> tuple[str, str]:
    """Wählt OOT nur nach vollständiger Coverage: AAPL und AMZN oder Fallback."""
    profiles = resolve_profiles(required_profiles)
    timeframes = tuple(required_timeframes)
    if not timeframes or any(timeframe not in TIMEFRAMES for timeframe in timeframes):
        raise ProfileDataError("OOT-Auswahl benötigt unterstützte Zeiteinheiten.")
    if not _is_fully_covered(coverage, "AAPL", profiles, timeframes):
        raise ProfileDataError("AAPL ist für die erforderlichen Profile/Zeiteinheiten nicht vollständig.")
    second = None
    if _is_fully_covered(coverage, "AMZN", profiles, timeframes):
        second = "AMZN"
    else:
        second = next(
            (
                ticker
                for ticker in sorted(coverage)
                if ticker != "AAPL"
                and _is_fully_covered(coverage, ticker, profiles, timeframes)
            ),
            None,
        )
    if second is None:
        raise ProfileDataError(
            "Kein vollständig abgedeckter zweiter Nicht-AAPL-Holdout-Ticker vorhanden."
        )
    return ("AAPL", second)


def build_manifest(
    *,
    profiles: str | Sequence[str],
    timeframes: Sequence[str],
    coverage: Mapping[str, Any],
    split_plans: Mapping[tuple[str, str], SplitPlan],
    holdout_tickers: Sequence[str],
) -> dict[str, Any]:
    """Formt Profil-, Coverage-, Zeit-Split- und Holdout-Daten zu Manifest-Metadaten."""
    selected = resolve_profiles(profiles)
    holdouts = tuple(dict.fromkeys(holdout_tickers))
    if "AAPL" not in holdouts or len(holdouts) < 2:
        raise ProfileDataError("Manifest-Holdout muss AAPL plus einen weiteren Ticker enthalten.")
    train_tickers = training_tickers(split_plans)
    overlap = sorted(train_tickers & set(holdouts))
    if overlap:
        raise ProfileDataError(
            "Holdout-Ticker dürfen nicht im Training enthalten sein: " + ", ".join(overlap)
        )
    for key, plan in split_plans.items():
        if plan.split == "holdout" and plan.ticker not in holdouts:
            raise ProfileDataError(f"Nicht deklarierter Holdout-Ticker: {plan.ticker}")
        if plan.split == "chronological" and plan.ticker in holdouts:
            raise ProfileDataError(f"Holdout-Ticker hat Trainingssplits erhalten: {plan.ticker}")
        if key != (plan.ticker, plan.timeframe):
            raise ProfileDataError("Split-Metadaten passen nicht zum Serien-Schlüssel.")
    represented_holdouts = {
        plan.ticker for plan in split_plans.values() if plan.split == "holdout"
    }
    if not set(holdouts).issubset(represented_holdouts):
        raise ProfileDataError("Manifest-Holdout hat keine vollständige OOT-Split-Zuordnung.")

    return {
        "profiles": {
            requested: list(resolve_profiles(requested))
            for requested in ([profiles] if isinstance(profiles, str) else profiles)
        },
        "timeframes": list(timeframes),
        "coverage_matrix": coverage,
        "splits": {
            f"{ticker}/{timeframe}": {
                "ticker": plan.ticker,
                "timeframe": plan.timeframe,
                "split_type": plan.split,
                **dict(plan.metadata),
            }
            for (ticker, timeframe), plan in sorted(split_plans.items())
        },
        "holdout": {
            "tickers": list(holdouts),
            "selection_basis": "coverage_only_no_performance_or_pnl_input",
            "excluded_from_training": True,
            "profile_dependencies": list(selected),
            "timeframes": list(timeframes),
        },
    }


def build_causal_state(
    close: Sequence[float],
    high: Sequence[float],
    low: Sequence[float],
    *,
    window: int = 20,
) -> dict[str, list[float]]:
    """Baut ausschließlich aus aktuellem/früheren Bars eine einfache Markt-State-Reihe."""
    if isinstance(window, bool) or not isinstance(window, int) or window < 1:
        raise ProfileDataError("window muss eine positive Ganzzahl sein.")
    if len(close) != len(high) or len(close) != len(low) or len(close) == 0:
        raise ProfileDataError("OHLC-Zeitreihen müssen gleich lang und nichtleer sein.")

    closes = [float(value) for value in close]
    highs = [float(value) for value in high]
    lows = [float(value) for value in low]
    if any(
        not math.isfinite(value)
        for values in (closes, highs, lows)
        for value in values
    ):
        raise ProfileDataError("OHLC-Werte müssen endlich sein.")

    means: list[float] = []
    returns: list[float] = []
    ranges: list[float] = []
    for index, value in enumerate(closes):
        start = max(0, index - window + 1)
        means.append(sum(closes[start : index + 1]) / (index - start + 1))
        previous = closes[index - 1] if index else value
        returns.append(0.0 if previous == 0 else value / previous - 1.0)
        ranges.append(0.0 if value == 0 else (highs[index] - lows[index]) / value)
    return {"rolling_mean": means, "return_1": returns, "range_fraction": ranges}


def load_inventory_metadata() -> dict[str, Any]:
    """Lädt nur die Inventur-Metadaten dieses Codeversuchs, keine CSV-Dateien."""
    return _read_json(INVENTORY_METADATA_PATH)


def existing_feature_generators() -> dict[str, Callable[[Any], Any]]:
    """Bindet die vorhandenen, in-memory compute_features APIs ohne Dateigeneratoren."""
    import annotate_extremes
    import ml4t_features
    import prepare_sma5_data

    def baseline_features(frame: Any) -> Any:
        # Ignore precomputed rolling/cross columns so raw OHLCV determines them
        # causally instead of trusting potentially full-series annotations.
        supplied = {"SMA(38)", "SMA(80)", "CrossSMA(38,80)", "RSI(21)"}
        existing = supplied & _frame_columns(frame)
        if existing and hasattr(frame, "drop"):
            frame = frame.drop(columns=sorted(existing))
        if "vw" not in _frame_columns(frame) and hasattr(frame, "__setitem__"):
            frame["vw"] = frame["c"]
        return annotate_extremes.compute_features(frame)

    return {
        "ml4t": ml4t_features.compute_features,
        "baseline": baseline_features,
        "sma_auto": prepare_sma5_data.compute_features,
    }


def _frame_columns(frame: Any) -> set[str]:
    return _column_names(frame)


def _frame_csv_bytes(frame: Any) -> bytes:
    if hasattr(frame, "to_csv"):
        rendered = frame.to_csv(index=False)
    elif isinstance(frame, Mapping):
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=list(frame))
        writer.writeheader()
        writer.writerow(frame)
        rendered = output.getvalue()
    else:
        raise ProfileDataError("Feature-Generator muss ein CSV-serialisierbares Objekt liefern.")
    if isinstance(rendered, bytes):
        return rendered
    if not isinstance(rendered, str):
        raise ProfileDataError("CSV-Serialisierung lieferte keinen Text oder Bytes.")
    return rendered.encode("utf-8")


def _new_output_target(target_id: str) -> Path:
    if (
        not isinstance(target_id, str)
        or not target_id
        or target_id in {".", ".."}
        or any(char in target_id for char in ("/", "\\", "\x00"))
    ):
        raise ProfileDataError("target_id muss ein einzelner Verzeichnisname sein.")
    package_root = Path(EXPERIMENT_DIR).resolve()
    output_parent = package_root / "generated"
    if output_parent.is_symlink():
        raise ProfileDataError("Feature-Ausgabe darf kein Symlink-Verzeichnis sein.")
    output_parent.mkdir(exist_ok=True)
    target = output_parent / target_id
    if target.is_symlink() or target.exists():
        raise FileExistsError(f"Feature-Ausgabeziel existiert bereits: {target}")
    if target.parent.resolve() != output_parent.resolve():
        raise ProfileDataError("Feature-Ausgabeziel liegt außerhalb des Pakets.")
    return target


def generate_profile_artifacts(
    profiles: str | Sequence[str],
    raw_frame: Any,
    target_id: str,
    generators: Mapping[str, Callable[[Any], Any]] | None = None,
) -> Path:
    """Führt reine In-Memory-Feature-APIs aus und schreibt exklusiv in ein neues P2-Ziel.

    Generatoren erhalten einen Frame und liefern einen Frame zurück. Dateisystem-
    Generatoren oder destruktive Dataset-Preparation-APIs werden nicht aufgerufen.
    """
    selected = resolve_profiles(profiles)
    if generators is None:
        generators = existing_feature_generators()
    missing_raw = [name for name in RAW_REQUIRED_COLUMNS if name not in _frame_columns(raw_frame)]
    if missing_raw:
        raise ProfileDataError(
            "Rohdatenquelle hat Pflichtspalten nicht: " + ", ".join(missing_raw)
        )
    target = _new_output_target(target_id)
    frames: dict[str, Any] = {}
    for profile in selected:
        generator = generators.get(profile)
        if not callable(generator):
            raise ProfileDataError(
                f"Kein reiner Feature-Generator für Profil {profile} angegeben."
            )
        source = raw_frame.copy() if hasattr(raw_frame, "copy") else raw_frame
        output = generator(source)
        validate_profile_features(profile, _frame_columns(output))
        frames[profile] = output

    encoded = {
        f"{profile}.csv": _frame_csv_bytes(frame)
        for profile, frame in frames.items()
    }
    target.mkdir(exist_ok=False)
    for filename, contents in encoded.items():
        destination = target / filename
        with destination.open("xb") as output_file:
            output_file.write(contents)
    return target
