"""Diskrete Kaplan-Meier-Überlebenskurve für A30 (Plan §1.3).

Zeitachse sind Kerzen ab Einstieg, Ereignis ist der KO. Die Kerneingabe
ist eine Folge von ``(beobachtungszeit, ereignis)``-Paaren je Einstieg:
beobachtungszeit = ``bars_to_ko`` bei KO, sonst ``obs_bars``;
``ereignis=True`` für KO, ``False`` für zensiert. Zensierte in ``k``
sind in ``k`` noch im Risikoset und werden erst danach entfernt. Die
Kurve endet an der maximalen Beobachtungszeit; darüber wird nichts
fortgeschrieben.
"""

import operator
from collections import Counter


HORIZONS = (1, 5, 20, 60)
KM_FIELDS = (
    "k",
    "at_risk",
    "n_events",
    "n_censored_at_k",
    "survival",
)


def _positive_int(value, label="Beobachtungszeit"):
    if isinstance(value, bool):
        raise ValueError(
            f"{label} muss positiv ganzzahlig sein, nicht {value!r}"
        )
    try:
        result = operator.index(value)
    except TypeError:
        raise ValueError(
            f"{label} muss positiv ganzzahlig sein, nicht {value!r}"
        ) from None
    if result < 1:
        raise ValueError(f"{label} muss positiv sein, nicht {value!r}")
    return result


def kaplan_meier_table(observations):
    """Diskrete KM-Tabelle für ``(beobachtungszeit, ereignis)``-Paare.

    Je Kerze ``k = 1 .. max(beobachtungszeit)`` eine Zeile mit
    ``k, at_risk, n_events, n_censored_at_k, survival``; dabei gilt
    ``S(0) = 1`` und ``S(k) = S(k-1) * (1 - d(k)/at_risk(k))``. Leere
    Eingabe ergibt eine leere Tabelle.
    """
    pairs = [
        (_positive_int(zeit), bool(ereignis))
        for zeit, ereignis in observations
    ]
    if not pairs:
        return []

    events = Counter(zeit for zeit, ereignis in pairs if ereignis)
    censored = Counter(zeit for zeit, ereignis in pairs if not ereignis)
    max_time = max(zeit for zeit, _ereignis in pairs)

    table = []
    survival = 1.0
    at_risk = len(pairs)
    for k in range(1, max_time + 1):
        n_events = events.get(k, 0)
        n_censored_at_k = censored.get(k, 0)
        survival *= 1 - n_events / at_risk
        table.append(
            {
                "k": k,
                "at_risk": at_risk,
                "n_events": n_events,
                "n_censored_at_k": n_censored_at_k,
                "survival": survival,
            }
        )
        at_risk -= n_events + n_censored_at_k
    return table


def survival_at_horizons(table, horizons=HORIZONS):
    """Überlebenswerte ``S(h)`` je Horizont (``None`` jenseits der Kurve)."""
    by_k = {row["k"]: row["survival"] for row in table}
    result = {}
    for horizon in horizons:
        k = _positive_int(horizon, label="Horizont")
        result[k] = by_k.get(k)
    return result


def median_survival(table):
    """Kleinstes ``k`` mit ``S(k) <= 0,5``, sonst ``None``."""
    for row in table:
        if row["survival"] <= 0.5:
            return row["k"]
    return None


def observations_from_records(records):
    """KM-Eingabe aus Per-Entry-Records (Schema §1.2) ableiten.

    KO: ``(bars_to_ko, True)``; zensiert: ``(obs_bars, False)``. Genau
    eines von ``ko``/``censored`` muss gesetzt sein.
    """
    observations = []
    for record in records:
        ko = record["ko"]
        censored = record["censored"]
        if bool(ko) == bool(censored):
            raise ValueError(
                "Record muss genau eines von ko/censored setzen: "
                f"ko={ko!r}, censored={censored!r}"
            )
        if ko:
            zeit = _positive_int(record["bars_to_ko"], label="bars_to_ko")
            observations.append((zeit, True))
        else:
            zeit = _positive_int(record["obs_bars"], label="obs_bars")
            observations.append((zeit, False))
    return observations
