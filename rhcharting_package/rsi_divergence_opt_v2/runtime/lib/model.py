"""Reines Python-Inferenzmodell (Softmax-Linear) fuer rsi_divergence_opt."""
from __future__ import annotations

import math
from typing import Dict, List, Sequence

CLASS_MAP = (-1, 0, 1)


def softmax(logits: Sequence[float]) -> List[float]:
    m = max(logits)
    exps = [math.exp(v - m) for v in logits]
    total = sum(exps)
    return [v / total for v in exps]


def predict_proba(features: Sequence[Sequence[float]],
                  scaler: Dict[str, List[float]],
                  model: Dict[str, object]) -> List[List[float]]:
    means = [float(v) for v in scaler["mean"]]
    stds = [max(float(v), 1e-9) for v in scaler["std"]]
    weights = [[float(v) for v in row] for row in model["weights"]]
    bias = [float(v) for v in model["bias"]]
    out: List[List[float]] = []
    for row in features:
        scaled = [(float(x) - m) / s for x, m, s in zip(row, means, stds)]
        logits = [
            sum(w * x for w, x in zip(wrow, scaled)) + b
            for wrow, b in zip(weights, bias)
        ]
        out.append(softmax(logits))
    return out


def suppress_signal_clusters(probs: Sequence[Sequence[float]], threshold: float,
                             cooldown_bars: int = 5) -> List[int]:
    """NMS analog rl_trader/env.py (Klassen 0=Hoch, 1=Neutral, 2=Tief)."""
    n = len(probs)
    raw = [1] * n
    high_mask = [probs[i][0] >= threshold for i in range(n)]
    low_mask = [probs[i][2] >= threshold for i in range(n)]
    for i in range(n):
        h = high_mask[i]
        l = low_mask[i]
        if h and l:
            h = probs[i][0] >= probs[i][2]
            l = probs[i][2] > probs[i][0]
        raw[i] = 0 if h else (2 if l else 1)
    filtered = list(raw)
    for cls in (0, 2):
        cand = [i for i in range(n) if raw[i] == cls]
        order = sorted(cand, key=lambda i: (-probs[i][cls], i))
        kept: List[int] = []
        for idx in order:
            if all(abs(idx - k) >= cooldown_bars for k in kept):
                kept.append(idx)
            else:
                filtered[idx] = 1
    return filtered
