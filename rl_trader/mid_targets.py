"""Kausale Mean-Reversion-Ziele (A13 / P1).

Reine, seiteneffektfreie Funktionen: Sie lesen ausschließlich die übergebenen
Arrays und verändern sie nicht. Das Ziel einer Position ist die Mitte zwischen
dem Einstiegskurs und dem Gegenextrem im Fenster der letzten beiden
SMA-Kreuzungen.

Definitionen
------------
* ``C(t)``  = Indizes ``i <= t`` mit ``cross[i] != 0``.
* ``c1``    = größter Index in ``C(t)`` (letzte Kreuzung).
* ``c2``    = größter Index in ``C(t)`` mit ``i < c1`` (vorletzte Kreuzung).
* ``W(t)``  = ``[c2..t]`` (inklusive) und nur definiert, wenn ``|C(t)| >= 2``.

Long (unteres Extremum, ``d=+1``): ``mid_long = (close + max(high[W])) / 2``,
nur wenn ``max(high[W]) > close``; ``ext_idx_long`` ist der früheste Index des
Maximums. Short (oberes Extremum, ``d=-1``) analog mit ``min(low[W])`` und
``min(low[W]) < close``.

Der Parameter ``max_window`` deckelt die Fensterlänge: Der effektive Start ist
``max(c2, t - max_window + 1)``, damit die Berechnung im Worst Case ``O(n*w)``
bleibt. Fehlt das Fenster oder ist die jeweilige Bedingung nicht erfüllt, sind
die Zielwerte ``NaN``, die Extrem-Indizes ``-1`` und die ``valid_*``-Flags
``False``.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass(frozen=True)
class MidTargets:
    """Vektorisierte Mean-Reversion-Ziele je Bar ``t``.

    Alle Arrays haben die Länge der Eingabereihen. ``window_start`` enthält
    den effektiven (ggf. durch ``max_window`` gekappten) Fensterstart oder
    ``-1``, wenn kein Fenster existiert.
    """

    mid_long: np.ndarray        # (n,) float64, NaN wenn ungültig
    mid_short: np.ndarray       # (n,) float64, NaN wenn ungültig
    ext_idx_long: np.ndarray    # (n,) int64, -1 wenn ungültig
    ext_idx_short: np.ndarray   # (n,) int64, -1 wenn ungültig
    window_start: np.ndarray    # (n,) int64, -1 wenn kein Fenster
    valid_long: np.ndarray      # (n,) bool
    valid_short: np.ndarray     # (n,) bool


def mr_window_start(cross: np.ndarray, idx: int) -> Optional[int]:
    """Liefert ``c2`` für die Bar ``idx`` oder ``None`` ohne gültiges Fenster.

    Es werden nur Kreuzungen bis einschließlich ``idx`` betrachtet; spätere
    Bars beeinflussen das Ergebnis nicht (kein Lookahead).
    """
    n = len(cross)
    if n == 0 or idx < 0:
        return None
    letzte = min(int(idx), n - 1)
    c1: Optional[int] = None
    for i in range(letzte, -1, -1):
        if cross[i] == 0:
            continue
        if c1 is None:
            c1 = i
        else:
            return i
    return None


def mr_mid_targets(high: np.ndarray, low: np.ndarray, close: np.ndarray,
                   cross: np.ndarray, max_window: int = 500) -> MidTargets:
    """Berechnet die kausalen Mean-Reversion-Ziele für alle Bars.

    ``high``, ``low``, ``close`` und ``cross`` müssen dieselbe Länge haben.
    ``max_window`` begrenzt die Fensterlänge (inklusive Start- und Endbar).
    """
    high = np.asarray(high, dtype=float)
    low = np.asarray(low, dtype=float)
    close = np.asarray(close, dtype=float)
    cross = np.asarray(cross)
    n = len(close)
    if not (len(high) == len(low) == len(cross) == n):
        raise ValueError("high, low, close und cross müssen gleich lang sein")
    max_window = int(max_window)
    if max_window < 1:
        raise ValueError("max_window muss >= 1 sein")

    mid_long = np.full(n, np.nan)
    mid_short = np.full(n, np.nan)
    ext_idx_long = np.full(n, -1, dtype=np.int64)
    ext_idx_short = np.full(n, -1, dtype=np.int64)
    window_start = np.full(n, -1, dtype=np.int64)
    valid_long = np.zeros(n, dtype=bool)
    valid_short = np.zeros(n, dtype=bool)

    # Monotone Deques: vorne steht jeweils das Extremum mit dem frühesten Index.
    # Bei Gleichstand werden ältere Indizes nicht entfernt (strikte Vergleiche),
    # damit der früheste Index gewinnt.
    max_high: deque[int] = deque()
    min_low: deque[int] = deque()

    c1 = -1
    c2 = -1
    for t in range(n):
        if cross[t] != 0:
            c2 = c1
            c1 = t

        while max_high and high[max_high[-1]] < high[t]:
            max_high.pop()
        max_high.append(t)
        while min_low and low[min_low[-1]] > low[t]:
            min_low.pop()
        min_low.append(t)

        if c2 < 0:
            continue

        start = max(c2, t - max_window + 1)
        window_start[t] = start

        while max_high[0] < start:
            max_high.popleft()
        while min_low[0] < start:
            min_low.popleft()

        hi_idx = max_high[0]
        if high[hi_idx] > close[t]:
            valid_long[t] = True
            mid_long[t] = (close[t] + high[hi_idx]) / 2.0
            ext_idx_long[t] = hi_idx

        lo_idx = min_low[0]
        if low[lo_idx] < close[t]:
            valid_short[t] = True
            mid_short[t] = (close[t] + low[lo_idx]) / 2.0
            ext_idx_short[t] = lo_idx

    return MidTargets(
        mid_long=mid_long,
        mid_short=mid_short,
        ext_idx_long=ext_idx_long,
        ext_idx_short=ext_idx_short,
        window_start=window_start,
        valid_long=valid_long,
        valid_short=valid_short,
    )
