"""Post-processing: class mapping and threshold/cooldown signal suppression.

Identical logic to ``train_turning_points.suppress_signal_clusters``.
"""

import numpy as np

# Model class index -> output signal (-1 high, 0 neutral, +1 low)
CLASS_MAP = {0: -1, 1: 0, 2: 1}


def suppress_signal_clusters(probs, threshold, cooldown_bars=5):
    """Return class-index array (0 high, 1 neutral, 2 low) after threshold + NMS."""
    probs = np.asarray(probs, dtype=np.float32)
    n = len(probs)
    raw = np.ones(n, dtype=int)
    high_mask = probs[:, 0] >= threshold
    low_mask = probs[:, 2] >= threshold
    both = high_mask & low_mask
    high_mask = high_mask & (~both | (probs[:, 0] >= probs[:, 2]))
    low_mask = low_mask & (~both | (probs[:, 2] > probs[:, 0]))
    raw[high_mask] = 0
    raw[low_mask] = 2

    filtered = raw.copy()
    for cls in (0, 2):
        cand = np.where(raw == cls)[0]
        order = cand[np.argsort(probs[cand, cls])[::-1]]
        kept = []
        for idx in order:
            if all(abs(int(idx) - int(k)) >= cooldown_bars for k in kept):
                kept.append(idx)
            else:
                filtered[idx] = 1
    return filtered
