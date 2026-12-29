#!/usr/bin/env python3
"""RHCharting Model Package v1 adapter for ``turning_point_baseline_opt``.

Usage (working directory = package root):
    python runtime/adapter.py --request <request.json> --response <response.json>

Reads OHLCV(+optional vw) bars, computes all 16 model features itself,
scales with ``artifacts/feature_scaler.joblib`` and runs the MLP.
Strictly offline, deterministic and side-effect free except for the response
file.  Exit code 0 on success, != 0 with a message on stderr on failure (and
no response file is written).
"""

import sys

# Never create __pycache__ inside the package while importing the local lib.
sys.dont_write_bytecode = True

import argparse
import json
import math
from pathlib import Path

import joblib
import numpy as np

RUNTIME_DIR = Path(__file__).resolve().parent
PACKAGE_ROOT = RUNTIME_DIR.parent
if str(RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(RUNTIME_DIR))

from lib.features import FEATURE_COLS, compute_features  # noqa: E402
from lib.model import TurningPointMLP  # noqa: E402
from lib.postproc import CLASS_MAP, suppress_signal_clusters  # noqa: E402


class AdapterError(ValueError):
    """Expected, user-facing validation/runtime error."""


def _resolve_package_path(rel_path):
    if not isinstance(rel_path, str) or not rel_path:
        raise AdapterError("Manifest-Pfad fehlt oder ist kein String")
    candidate = (PACKAGE_ROOT / rel_path).resolve()
    try:
        candidate.relative_to(PACKAGE_ROOT)
    except ValueError as exc:
        raise AdapterError(f"Manifest-Pfad verlässt die Paketwurzel: {rel_path}") from exc
    if not candidate.is_file():
        raise AdapterError(f"Datei nicht gefunden: {rel_path}")
    return candidate


def _artifact_path(manifest, role):
    for artifact in manifest.get("artifacts", []):
        if artifact.get("role") == role:
            return _resolve_package_path(artifact.get("path"))
    raise AdapterError(f"Artefakt mit Rolle '{role}' fehlt im Manifest")


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_finite_number(value, label):
    if not _is_number(value):
        raise AdapterError(f"{label} muss eine Zahl sein")
    number = float(value)
    if not math.isfinite(number):
        raise AdapterError(f"{label} muss endlich sein")
    return number


def _load_bars(request, manifest):
    if not isinstance(request, dict):
        raise AdapterError("Request muss ein JSON-Objekt sein")
    if request.get("schema") != "rhcharting.model-request":
        raise AdapterError("Request-schema muss 'rhcharting.model-request' sein")
    if request.get("schema_version") != 1:
        raise AdapterError("Request-schema_version muss 1 sein")
    bars = request.get("bars")
    if not isinstance(bars, list) or not bars:
        raise AdapterError("Request enthält keine bars")

    min_bars = int(manifest["inputs"]["min_bars"])
    if len(bars) < min_bars:
        raise AdapterError(
            f"Zu wenige Bars: {len(bars)} übergeben, mindestens {min_bars} erforderlich"
        )

    n = len(bars)
    t = np.empty(n, dtype=np.float64)
    o = np.empty(n, dtype=np.float64)
    h = np.empty(n, dtype=np.float64)
    l = np.empty(n, dtype=np.float64)
    c = np.empty(n, dtype=np.float64)
    v = np.empty(n, dtype=np.float64)
    vw = np.empty(n, dtype=np.float64)
    missing_vw = 0
    previous_t = None

    for i, bar in enumerate(bars):
        if not isinstance(bar, dict):
            raise AdapterError(f"Bar {i} ist kein Objekt")
        for key in ("t", "o", "h", "l", "c", "v"):
            if key not in bar:
                raise AdapterError(f"Bar {i}: Spalte '{key}' fehlt")
        ti = _check_finite_number(bar["t"], f"Bar {i}: t")
        if previous_t is not None and ti <= previous_t:
            raise AdapterError(
                f"Bar {i}: t ist nicht streng aufsteigend (Duplikate/Reihenfolge)"
            )
        previous_t = ti
        oi = _check_finite_number(bar["o"], f"Bar {i}: o")
        hi = _check_finite_number(bar["h"], f"Bar {i}: h")
        li = _check_finite_number(bar["l"], f"Bar {i}: l")
        ci = _check_finite_number(bar["c"], f"Bar {i}: c")
        vi = _check_finite_number(bar["v"], f"Bar {i}: v")
        if vi < 0:
            raise AdapterError(f"Bar {i}: v muss >= 0 sein")
        if hi < max(oi, ci) or li > min(oi, ci) or hi < li:
            raise AdapterError(f"Bar {i}: inkonsistente OHLC-Werte (h/l/o/c)")

        t[i], o[i], h[i], l[i], c[i], v[i] = ti, oi, hi, li, ci, vi
        raw_vw = bar.get("vw")
        if raw_vw is None:
            missing_vw += 1
            vw[i] = ci
        else:
            vw[i] = _check_finite_number(raw_vw, f"Bar {i}: vw")

    return t, o, h, l, c, v, vw, missing_vw


def _resolve_params(request, manifest):
    evaluation = manifest.get("evaluation", {})
    default_threshold = float(evaluation.get("threshold", 0.5))
    default_cooldown = int(evaluation.get("cooldown_bars", 5))

    raw_params = request.get("params", {})
    if raw_params is None:
        raw_params = {}
    if not isinstance(raw_params, dict):
        raise AdapterError("params muss ein JSON-Objekt sein")

    threshold = default_threshold
    if "threshold" in raw_params and raw_params["threshold"] is not None:
        threshold = _check_finite_number(raw_params["threshold"], "params.threshold")
        if not (0.0 <= threshold <= 1.0):
            raise AdapterError("params.threshold muss zwischen 0 und 1 liegen")

    cooldown = default_cooldown
    if "cooldown_bars" in raw_params and raw_params["cooldown_bars"] is not None:
        value = raw_params["cooldown_bars"]
        if isinstance(value, bool) or not _is_number(value):
            raise AdapterError("params.cooldown_bars muss eine ganze Zahl sein")
        if isinstance(value, float):
            if not value.is_integer():
                raise AdapterError("params.cooldown_bars muss eine ganze Zahl sein")
            value = int(value)
        if value < 0:
            raise AdapterError("params.cooldown_bars muss >= 0 sein")
        cooldown = int(value)

    ignored = sorted(
        key for key in raw_params if key not in ("threshold", "cooldown_bars")
    )
    return threshold, cooldown, ignored


def run_adapter(request, manifest):
    t, o, h, l, c, v, vw, missing_vw = _load_bars(request, manifest)
    threshold, cooldown, ignored_params = _resolve_params(request, manifest)
    n = len(c)

    warnings = []
    if missing_vw:
        warnings.append("vw fehlt oder ist leer: Close wird als VWAP verwendet")
    for key in ignored_params:
        warnings.append(f"Unbekannter Parameter ignoriert: {key}")

    timeframe = request.get("timeframe")
    timeframes = manifest.get("inputs", {}).get("timeframes", [])
    if timeframe and timeframes and timeframe not in timeframes:
        warnings.append(
            f"Timeframe '{timeframe}' ist nicht trainiert (erlaubt: {', '.join(timeframes)})"
        )

    config_path = _artifact_path(manifest, "config")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    feature_cols = list(config["data"]["feature_list"])
    if feature_cols != FEATURE_COLS:
        raise AdapterError("Paket-Konfiguration passt nicht zur Feature-Pipeline")
    features = compute_features(o, h, l, c, v, vw)
    if features.shape[1] != len(FEATURE_COLS):
        raise AdapterError("Feature-Matrix hat unerwartete Spaltenzahl")

    valid = np.isfinite(features).all(axis=1)
    X = np.where(np.isfinite(features), features, 0.0).astype(np.float64)

    scaler = joblib.load(_artifact_path(manifest, "scaler"))
    with np.errstate(all="ignore"):
        scaled = scaler.transform(X)
    scaled = np.nan_to_num(scaled, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)

    hidden_dims = list(config["architecture"]["hidden_dims"])
    model = TurningPointMLP.from_npz(
        _artifact_path(manifest, "weights"), hidden_dims=hidden_dims, num_classes=3
    )

    probs = np.zeros((n, 3), dtype=np.float32)
    probs[:, 1] = 1.0
    if valid.any():
        probs_valid = model.predict_proba(scaled[valid])
        if not np.isfinite(probs_valid).all():
            bad = ~np.isfinite(probs_valid).all(axis=1)
            probs_valid[bad] = np.array([0.0, 1.0, 0.0], dtype=np.float32)
            valid_indices = np.flatnonzero(valid)
            valid[valid_indices[bad]] = False
        probs[valid] = probs_valid

    raw_idx = suppress_signal_clusters(probs, float(threshold), cooldown_bars=1)
    filt_idx = suppress_signal_clusters(probs, float(threshold), cooldown_bars=int(cooldown))
    raw_idx = np.where(valid, raw_idx, 1)
    filt_idx = np.where(valid, filt_idx, 1)
    raw_signal = np.array([CLASS_MAP[int(i)] for i in raw_idx], dtype=int)
    signal = np.array([CLASS_MAP[int(i)] for i in filt_idx], dtype=int)

    outputs = {
        "prob_high": [float(probs[i, 0]) if valid[i] else None for i in range(n)],
        "prob_neutral": [float(probs[i, 1]) if valid[i] else None for i in range(n)],
        "prob_low": [float(probs[i, 2]) if valid[i] else None for i in range(n)],
        "signal": [int(x) for x in signal],
        "raw_signal": [int(x) for x in raw_signal],
        "confidence": [float(probs[i].max()) if valid[i] else None for i in range(n)],
        "valid_features": [bool(x) for x in valid],
    }

    declared = [out["key"] for out in manifest["outputs"]]
    if set(outputs) != set(declared):
        raise AdapterError("Adapter-Ausgaben passen nicht zu den deklarierten outputs")
    ordered_outputs = {key: outputs[key] for key in declared}

    for key, values in ordered_outputs.items():
        if len(values) != n:
            raise AdapterError(f"Länge von {key} passt nicht zu bars")
        for value in values:
            if isinstance(value, float) and not math.isfinite(value):
                raise AdapterError(f"Nicht-endlicher Wert in {key}")

    response = {
        "schema": "rhcharting.model-output",
        "schema_version": 1,
        "model_id": manifest["id"],
        "model_version": manifest["version"],
        "bars": n,
        "outputs": ordered_outputs,
        "warnings": warnings,
        "meta": {
            "threshold": float(threshold),
            "cooldown_bars": int(cooldown),
            "feature_count": len(feature_cols),
            "valid_bars": int(valid.sum()),
            "vw_source": "close_fallback" if missing_vw else "request",
        },
    }
    return response


def main(argv=None):
    parser = argparse.ArgumentParser(description="RHCharting model package v1 adapter")
    parser.add_argument("--request", required=True)
    parser.add_argument("--response", required=True)
    args = parser.parse_args(argv)

    try:
        manifest = json.loads((PACKAGE_ROOT / "model.json").read_text(encoding="utf-8"))
        request = json.loads(Path(args.request).read_text(encoding="utf-8"))
        response = run_adapter(request, manifest)
        payload = json.dumps(response, ensure_ascii=False, allow_nan=False)
        Path(args.response).write_text(payload, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001 - convert every error to a clean non-zero exit
        print(f"Adapter-Fehler: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
