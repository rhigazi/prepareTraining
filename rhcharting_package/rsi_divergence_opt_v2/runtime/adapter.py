#!/usr/bin/env python3
"""RHCharting Model Package v1 adapter for ``rsi_divergence_opt`` v2 (A46).

Usage (working directory = package root):
    python runtime/adapter.py --request <request.json> --response <response.json>

Alle Divergenz-/SMA-Parameter sind ueber ``params`` variierbar und werden
gegen die im Manifest deklarierten Typen/Bereiche validiert. Unbekannte
Parameter werden dokumentiert ignoriert. Offline, deterministisch, stdlib.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import json
import math
from pathlib import Path

RUNTIME_DIR = Path(__file__).resolve().parent
PACKAGE_ROOT = RUNTIME_DIR.parent
if str(RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(RUNTIME_DIR))

from lib.features import FEATURE_COLS, compute_features  # noqa: E402
from lib.model import CLASS_MAP, predict_proba, suppress_signal_clusters  # noqa: E402


class AdapterError(ValueError):
    """Expected, user-facing validation/runtime error."""


def _resolve_package_path(rel_path):
    if not isinstance(rel_path, str) or not rel_path:
        raise AdapterError("Manifest-Pfad fehlt")
    candidate = (PACKAGE_ROOT / rel_path).resolve()
    try:
        candidate.relative_to(PACKAGE_ROOT)
    except ValueError as exc:
        raise AdapterError(f"Manifest-Pfad verlaesst Paketwurzel: {rel_path}") from exc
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
        raise AdapterError("Request enthaelt keine bars")
    min_bars = int(manifest["inputs"]["min_bars"])
    if len(bars) < min_bars:
        raise AdapterError(
            f"Zu wenige Bars: {len(bars)} uebergeben, mindestens {min_bars} erforderlich")
    t, o, h, l, c, v, vw = [], [], [], [], [], [], []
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
            raise AdapterError(f"Bar {i}: t ist nicht streng aufsteigend")
        previous_t = ti
        oi = _check_finite_number(bar["o"], f"Bar {i}: o")
        hi = _check_finite_number(bar["h"], f"Bar {i}: h")
        li = _check_finite_number(bar["l"], f"Bar {i}: l")
        ci = _check_finite_number(bar["c"], f"Bar {i}: c")
        vi = _check_finite_number(bar["v"], f"Bar {i}: v")
        if vi < 0:
            raise AdapterError(f"Bar {i}: v muss >= 0 sein")
        if hi < max(oi, ci) or li > min(oi, ci) or hi < li:
            raise AdapterError(f"Bar {i}: inkonsistente OHLC-Werte")
        t.append(ti)
        o.append(oi)
        h.append(hi)
        l.append(li)
        c.append(ci)
        v.append(vi)
        raw_vw = bar.get("vw")
        if raw_vw is None:
            missing_vw += 1
            vw.append(ci)
        else:
            vw.append(_check_finite_number(raw_vw, f"Bar {i}: vw"))
    return t, o, h, l, c, v, vw, missing_vw


def _validate_param_value(key, value, spec):
    label = f"params.{key}"
    ptype = spec.get("type")
    if ptype == "integer":
        if isinstance(value, bool) or not _is_number(value):
            raise AdapterError(f"{label} muss eine ganze Zahl sein")
        number = float(value)
        if not math.isfinite(number) or not number.is_integer():
            raise AdapterError(f"{label} muss eine ganze Zahl sein")
        ivalue = int(number)
        if "min" in spec and ivalue < int(spec["min"]):
            raise AdapterError(f"{label} muss >= {spec['min']} sein")
        if "max" in spec and ivalue > int(spec["max"]):
            raise AdapterError(f"{label} muss <= {spec['max']} sein")
        return ivalue
    if ptype == "number":
        number = _check_finite_number(value, label)
        if "min" in spec and number < float(spec["min"]):
            raise AdapterError(f"{label} muss >= {spec['min']} sein")
        if "max" in spec and number > float(spec["max"]):
            raise AdapterError(f"{label} muss <= {spec['max']} sein")
        return number
    if ptype == "enum":
        allowed = spec.get("values") or []
        if not isinstance(value, str) or value not in allowed:
            raise AdapterError(f"{label} muss in {allowed} liegen")
        return value
    raise AdapterError(f"Manifest-Parameter {key}: unbekannter Typ {ptype!r}")


def _resolve_params(request, manifest):
    """Loest alle Manifest-Parameter mit Defaults + Request-Overrides auf."""
    evaluation = manifest.get("evaluation", {})
    specs = evaluation.get("parameters", {})
    raw_params = request.get("params", {})
    if raw_params is None:
        raw_params = {}
    if not isinstance(raw_params, dict):
        raise AdapterError("params muss ein JSON-Objekt sein")
    resolved = {}
    for key, spec in specs.items():
        if key in raw_params and raw_params[key] is not None:
            value = raw_params[key]
        else:
            if "default" not in spec:
                raise AdapterError(f"Manifest-Parameter {key}: default fehlt")
            value = spec["default"]
        resolved[key] = _validate_param_value(key, value, spec)
    if resolved["threshold"] < 0.0 or resolved["threshold"] > 1.0:
        raise AdapterError("params.threshold muss zwischen 0 und 1 liegen")
    if resolved["cooldown_bars"] < 0:
        raise AdapterError("params.cooldown_bars muss >= 0 sein")
    if resolved.get("sma_fast", 0) >= resolved.get("sma_slow", 1):
        raise AdapterError("params.sma_fast muss kleiner als params.sma_slow sein")
    ignored = sorted(k for k in raw_params if k not in specs)
    return resolved, ignored


def run_adapter(request, manifest):
    t, o, h, l, c, v, vw, missing_vw = _load_bars(request, manifest)
    params, ignored_params = _resolve_params(request, manifest)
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
            f"Timeframe '{timeframe}' ist nicht trainiert (erlaubt: {', '.join(timeframes)})")
    scaler = json.loads(_artifact_path(manifest, "scaler").read_text(encoding="utf-8"))
    model = json.loads(_artifact_path(manifest, "model").read_text(encoding="utf-8"))
    # Alle Feature-/Signalparameter kommen variabel aus params (keine festen
    # divergence_params aus einem Config-Artefakt).
    div_params = {
        "rsi_period": int(params["rsi_period"]),
        "lookback": int(params["lookback"]),
        "min_gap": int(params["min_gap"]),
        "mode": str(params["mode"]),
        "tolerance": float(params["tolerance"]),
        "price_tolerance_atr": float(params["price_tolerance_atr"]),
        "atr_period": int(params["atr_period"]),
        "sma_fast": int(params["sma_fast"]),
        "sma_slow": int(params["sma_slow"]),
    }
    features = compute_features(o, h, l, c, v, div_params)
    if len(features) != n or (features and len(features[0]) != len(FEATURE_COLS)):
        raise AdapterError("Feature-Matrix hat unerwartete Form")
    warmup = int(manifest["inputs"]["warmup_bars"])
    valid = [i >= warmup for i in range(n)]
    probs = predict_proba(features, scaler, model)
    for i in range(n):
        if not valid[i] or not all(math.isfinite(x) for x in probs[i]):
            valid[i] = False
        else:
            total = sum(probs[i])
            if total <= 0.0 or not math.isfinite(total):
                valid[i] = False
            else:
                probs[i] = [x / total for x in probs[i]]
    threshold = float(params["threshold"])
    cooldown = int(params["cooldown_bars"])
    raw_idx = suppress_signal_clusters(probs, threshold, cooldown_bars=1)
    filt_idx = suppress_signal_clusters(probs, threshold, cooldown_bars=cooldown)
    raw_signal = [CLASS_MAP[int(raw_idx[i])] if valid[i] else 0 for i in range(n)]
    signal = [CLASS_MAP[int(filt_idx[i])] if valid[i] else 0 for i in range(n)]
    outputs = {
        "prob_high": [round(float(probs[i][0]), 12) if valid[i] else None for i in range(n)],
        "prob_neutral": [round(float(probs[i][1]), 12) if valid[i] else None for i in range(n)],
        "prob_low": [round(float(probs[i][2]), 12) if valid[i] else None for i in range(n)],
        "signal": [int(x) for x in signal],
        "raw_signal": [int(x) for x in raw_signal],
        "confidence": [round(float(max(probs[i])), 12) if valid[i] else None for i in range(n)],
        "valid_features": [bool(x) for x in valid],
    }
    declared = [out["key"] for out in manifest["outputs"]]
    if set(outputs) != set(declared):
        raise AdapterError("Adapter-Ausgaben passen nicht zu den deklarierten outputs")
    ordered_outputs = {key: outputs[key] for key in declared}
    for key, values in ordered_outputs.items():
        if len(values) != n:
            raise AdapterError(f"Laenge von {key} passt nicht zu bars")
        for value in values:
            if isinstance(value, float) and not math.isfinite(value):
                raise AdapterError(f"Nicht-endlicher Wert in {key}")
    meta = {
        "threshold": threshold,
        "cooldown_bars": cooldown,
        "feature_count": len(FEATURE_COLS),
        "valid_bars": int(sum(1 for x in valid if x)),
        "vw_source": "close_fallback" if missing_vw else "request",
        "divergence_mode": div_params["mode"],
        "params": {k: params[k] for k in sorted(params)},
    }
    response = {
        "schema": "rhcharting.model-output",
        "schema_version": 1,
        "model_id": manifest["id"],
        "model_version": manifest["version"],
        "bars": n,
        "outputs": ordered_outputs,
        "warnings": warnings,
        "meta": meta,
    }
    return response


def main(argv=None):
    parser = argparse.ArgumentParser(description="RHCharting model package v1 adapter (v2)")
    parser.add_argument("--request", required=True)
    parser.add_argument("--response", required=True)
    args = parser.parse_args(argv)
    try:
        manifest = json.loads((PACKAGE_ROOT / "model.json").read_text(encoding="utf-8"))
        request = json.loads(Path(args.request).read_text(encoding="utf-8"))
        response = run_adapter(request, manifest)
        payload = json.dumps(response, ensure_ascii=False, allow_nan=False)
        Path(args.response).write_text(payload, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"Adapter-Fehler: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
