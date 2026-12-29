"""Pure-NumPy inference for the TurningPointMLP architecture.

Architecture (eval mode, identical to the training checkpoint):
    for each hidden block: Linear -> BatchNorm1d -> SiLU -> Dropout(no-op)
    final: Linear -> softmax

Weights are shipped as ``artifacts/model_weights.npz``, extracted losslessly
from ``artifacts/turning_point_mlp.pt`` by ``build_rhcharting_package.py``.
Keeping inference in NumPy avoids pulling PyTorch/CUDA into RHCharting's
isolated model environment; the probabilities match the PyTorch reference
within float32 round-off (< 1e-6).
"""

import numpy as np


class TurningPointMLP:
    """NumPy implementation of the trained TurningPointMLP (eval mode)."""

    def __init__(self, weights, hidden_dims=None, num_classes=3, bn_eps=1e-5):
        self.weights = {k: np.asarray(v, dtype=np.float32) for k, v in weights.items()}
        self.hidden_dims = list(hidden_dims) if hidden_dims is not None else self._infer_hidden()
        self.num_classes = int(num_classes)
        self.bn_eps = float(bn_eps)

    @classmethod
    def from_npz(cls, path, hidden_dims=None, num_classes=3):
        with np.load(path, allow_pickle=False) as data:
            weights = {key: data[key] for key in data.files}
        return cls(weights, hidden_dims=hidden_dims, num_classes=num_classes)

    def _infer_hidden(self):
        linear_indices = sorted(
            int(k.split(".")[1])
            for k in self.weights
            if k.startswith("net.") and k.endswith(".weight")
        )
        # Hidden blocks start at 0, 4, 8, ...; the last Linear is the output head.
        hidden = []
        for idx in linear_indices[:-1]:
            hidden.append(int(self.weights[f"net.{idx}.weight"].shape[0]))
        return hidden

    def forward_logits(self, x):
        x = np.asarray(x, dtype=np.float32)
        if x.ndim == 1:
            x = x.reshape(1, -1)
        for block, _dim in enumerate(self.hidden_dims):
            li = 4 * block
            bi = li + 1
            x = x @ self.weights[f"net.{li}.weight"].T + self.weights[f"net.{li}.bias"]
            gamma = self.weights[f"net.{bi}.weight"]
            beta = self.weights[f"net.{bi}.bias"]
            mean = self.weights[f"net.{bi}.running_mean"]
            var = self.weights[f"net.{bi}.running_var"]
            x = (x - mean) / np.sqrt(var + np.float32(self.bn_eps)) * gamma + beta
            # SiLU / swish activation
            x = x / (np.float32(1.0) + np.exp(-x))
        out_idx = 4 * len(self.hidden_dims)
        x = x @ self.weights[f"net.{out_idx}.weight"].T + self.weights[f"net.{out_idx}.bias"]
        return x

    def predict_proba(self, x):
        logits = self.forward_logits(x).astype(np.float32, copy=False)
        shifted = logits - logits.max(axis=1, keepdims=True)
        expd = np.exp(shifted)
        return (expd / expd.sum(axis=1, keepdims=True)).astype(np.float32, copy=False)
