"""Self-contained runtime library for the RHCharting turning-point model package."""

from .features import FEATURE_COLS, compute_features
from .model import TurningPointMLP
from .postproc import CLASS_MAP, suppress_signal_clusters

__all__ = [
    "FEATURE_COLS",
    "compute_features",
    "TurningPointMLP",
    "CLASS_MAP",
    "suppress_signal_clusters",
]
