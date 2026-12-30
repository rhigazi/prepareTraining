#!/usr/bin/env python3
"""Build das RHCharting Model Package v1 fuer ``rsi_divergence_opt`` v2.0.0 (A46).

Neues, isoliertes Paketverzeichnis ``rhcharting_package/rsi_divergence_opt_v2``;
das A45-Paket (v1.0.0) bleibt unveraendert. Alle Divergenz- und SMA-Parameter
sind im Manifest deklariert, haben Defaults/Bereiche und sind im Adapter per
``params`` variierbar.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

sys.dont_write_bytecode = True

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PACKAGE_DIR = HERE / "rhcharting_package" / "rsi_divergence_opt_v2"
ZIP_PATH = HERE / "rhcharting_package" / "rsi_divergence_opt_v2.zip"
EXPERIMENT_DIR = HERE / "rl_trader" / "experiments" / "20261230_a46_rsi_divergence002"
BEST_PARAMS_CANDIDATES = [
    EXPERIMENT_DIR / "results" / "run001" / "best_params.json",
]
RAW_DIR = HERE / "raw_data"
MODEL_ID = "rsi_divergence_opt"
MODEL_VERSION = "2.0.0"
CREATED_AT = "2026-12-30T18:00:00Z"
WARMUP_BARS = 205
MIN_BARS = 240
TIMEFRAMES = ["5m", "15m", "1h"]
OOT_TICKERS = ("AAPL",)
TF_FROM_FILE = {"5Min": "5m", "15Min": "15m", "1Hour": "1h"}
LABEL_RULE = {
    "type": "swing_high_low",
    "window_left": 6,
    "window_right": 6,
    "min_move_atr": 1.5,
    "atr_period": 14,
    "future_horizon_bars": 6,
    "conflict_resolution": "larger ATR counter-move wins; tie -> neutral",
}
DEFAULT_PARAMS = {
    "rsi_period": 14, "lookback": 20, "min_gap": 5, "mode": "regular",
    "tolerance": 2.0, "price_tolerance_atr": 0.0, "atr_period": 14,
    "sma_fast": 38, "sma_slow": 80,
}
PARAMETER_SPECS = {
    "threshold": {"type": "number", "min": 0.4, "max": 0.7,
                  "step": 0.05, "default": 0.5},
    "cooldown_bars": {"type": "integer", "min": 1, "max": 20, "default": 5},
    "rsi_period": {"type": "integer", "min": 2, "max": 200,
                   "step": 1, "default": 14},
    "lookback": {"type": "integer", "min": 10, "max": 100,
                 "step": 1, "default": 20},
    "min_gap": {"type": "integer", "min": 1, "max": 200,
                "step": 1, "default": 5},
    "mode": {"type": "enum", "values": ["regular", "hidden", "both"],
             "default": "regular"},
    "tolerance": {"type": "number", "min": 0.0, "max": 99.0,
                  "step": 0.1, "default": 2.0},
    "price_tolerance_atr": {"type": "number", "min": 0.0, "max": 10.0,
                            "step": 0.01, "default": 0.0},
    "atr_period": {"type": "integer", "min": 2, "max": 200,
                   "step": 1, "default": 14},
    "sma_fast": {"type": "integer", "min": 2, "max": 199,
                 "step": 1, "default": 38},
    "sma_slow": {"type": "integer", "min": 3, "max": 200,
                 "step": 1, "default": 80},
}


def _clear_runtime_modules():
    for name in ("adapter", "lib", "lib.features", "lib.model"):
        sys.modules.pop(name, None)


def _add_runtime_to_path(package_dir: Path):
    """Frische Runtime-Module der Ziel-Paketwurzel laden (kein sys.modules-Cache)."""
    runtime_dir = str((Path(package_dir) / "runtime").resolve())
    sys.path[:] = [p for p in sys.path
                   if not str(Path(p).resolve()).endswith("/runtime")]
    sys.path.insert(0, runtime_dir)
    _clear_runtime_modules()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def load_best_params(experiment_dir: Path = EXPERIMENT_DIR) -> dict:
    for rel in ("results/run001/best_params.json",
                "results/run001/results.json"):
        path = Path(experiment_dir) / rel
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            params = dict(DEFAULT_PARAMS)
            if "params" in data and isinstance(data["params"], dict):
                params.update(data["params"])
            elif isinstance(data.get("selected"), dict):
                params.update(data["selected"].get("params", {}))
            return params
    return dict(DEFAULT_PARAMS)


def _clean_package(package_dir: Path):
    for path in list(package_dir.rglob("__pycache__")):
        shutil.rmtree(path, ignore_errors=True)
    for path in list(package_dir.rglob("*.pyc")):
        path.unlink(missing_ok=True)
    for path in list(package_dir.rglob(".venv")):
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)


def _load_ohlc(csv_path: Path):
    raw = pd.read_csv(csv_path)
    raw["_t"] = pd.to_datetime(raw["t"], utc=True, errors="coerce")
    raw = raw[raw["_t"].notna()].sort_values("_t", kind="mergesort")
    raw = raw.drop_duplicates(subset=["_t"], keep="last").reset_index(drop=True)
    return raw


def _dataset_rows(package_dir: Path, div_params: dict):
    _add_runtime_to_path(package_dir)
    from lib.features import compute_features  # noqa: E402
    from rsi_divergence import swing_labels  # noqa: E402
    splits = {"train": [], "val": [], "test": [], "oot": []}
    times = {"train": [], "val": [], "test": [], "oot": []}
    per_series = []
    for path in sorted(RAW_DIR.glob("*.csv")):
        ticker = path.name.split("_")[0]
        tf_raw = path.name.split("_")[1]
        tf = TF_FROM_FILE.get(tf_raw, tf_raw.lower())
        df = _load_ohlc(path)
        o = df["o"].to_numpy(float).tolist()
        h = df["h"].to_numpy(float).tolist()
        l = df["l"].to_numpy(float).tolist()
        c = df["c"].to_numpy(float).tolist()
        v = df["v"].to_numpy(float).tolist()
        feats = compute_features(o, h, l, c, v, div_params)
        labels, evaluated = swing_labels(np.asarray(h), np.asarray(l),
                                         np.asarray(c), 6, 6, 1.5, 14)
        labels_list = [int(x) for x in labels]
        evaluated_list = [bool(x) for x in evaluated]
        n = len(c)
        train_end = max(WARMUP_BARS + 10, int(n * 0.70))
        val_end = max(train_end + 10, int(n * 0.85))
        val_end = min(val_end, n - 1)
        train_end = min(train_end, val_end - 1)
        idx_ranges = ([("train", WARMUP_BARS, train_end),
                       ("val", train_end, val_end),
                       ("test", val_end, n)] if ticker not in OOT_TICKERS
                      else [("oot", WARMUP_BARS, n)])
        t_ms = (pd.to_datetime(df["_t"], utc=True).astype("int64") // 10**6).tolist()
        for split, start, end in idx_ranges:
            for i in range(start, end):
                if i >= n:
                    break
                times[split].append(t_ms[i])
                if not evaluated_list[i]:
                    continue
                cls = {-1: 0, 0: 1, 1: 2}[labels_list[i]]
                splits[split].append((feats[i], cls))
        per_series.append((ticker, tf, t_ms))
    return splits, times, per_series


def _softmax(logits: np.ndarray) -> np.ndarray:
    z = logits - logits.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def _train_softmax(X: np.ndarray, y: np.ndarray, seed: int = 42,
                   epochs: int = 400, lr: float = 0.5, l2: float = 1e-3):
    rng = np.random.default_rng(seed)
    n, d = X.shape
    classes = 3
    counts = np.bincount(y, minlength=classes).astype(float)
    class_weights = n / np.maximum(classes * counts, 1.0)
    sample_w = class_weights[y]
    mean = X.mean(axis=0)
    std = X.std(axis=0)
    std = np.where(std > 1e-9, std, 1.0)
    Xs = (X - mean) / std
    W = rng.normal(0.0, 0.01, size=(d, classes))
    b = np.zeros(classes)
    Y = np.eye(classes)[y]
    for _ in range(epochs):
        P = _softmax(Xs @ W + b)
        diff = (P - Y) * sample_w[:, None] / n
        grad_W = Xs.T @ diff + l2 * W
        grad_b = diff.sum(axis=0)
        W -= lr * grad_W
        b -= lr * grad_b
    return W, b, mean, std


def _proba(X: np.ndarray, W: np.ndarray, b: np.ndarray,
           mean: np.ndarray, std: np.ndarray):
    return _softmax(((X - mean) / std) @ W + b)


def _macro_f1(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    f1s = []
    for cls in range(3):
        tp = int(np.sum((y_true == cls) & (y_pred == cls)))
        fp = int(np.sum((y_true != cls) & (y_pred == cls)))
        fn = int(np.sum((y_true == cls) & (y_pred != cls)))
        if tp == 0:
            f1s.append(0.0)
        else:
            prec = tp / (tp + fp) if (tp + fp) else 0.0
            rec = tp / (tp + fn) if (tp + fn) else 0.0
            f1s.append(2 * prec * rec / (prec + rec) if (prec + rec) else 0.0)
    return float(sum(f1s) / 3.0)


def _fmt_ts(ms: int) -> str:
    return pd.Timestamp(int(ms), unit="ms", tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _make_smoke_request(package_dir: Path, manifest: dict, div_params: dict) -> dict:
    """Sucht ein 300-Bar-Fenster mit mindestens einem Signal (sonst erstes)."""
    _add_runtime_to_path(package_dir)
    from adapter import run_adapter  # noqa: E402
    candidates = [RAW_DIR / "AAPL_1Hour_tool.csv"] + sorted(RAW_DIR.glob("*_tool.csv"))
    best_req = None
    best_signal_count = -1
    for csv_path in candidates[:8]:
        ticker = csv_path.name.split("_")[0]
        tf = TF_FROM_FILE.get(csv_path.name.split("_")[1], "1h")
        df = _load_ohlc(csv_path)
        rows_all = []
        for ts, o_v, h_v, l_v, c_v, v_v, vw_v in zip(
                df["_t"], df["o"], df["h"], df["l"], df["c"], df["v"], df["vw"]):
            rows_all.append({
                "t": int(pd.Timestamp(ts).value // 10**6),
                "o": float(o_v), "h": float(h_v), "l": float(l_v),
                "c": float(c_v), "v": float(v_v), "vw": float(vw_v),
            })
        for start in range(0, max(len(rows_all) - 300, 0) + 1, 100):
            bars = rows_all[start:start + 300]
            if len(bars) < 300:
                continue
            req = {
                "schema": "rhcharting.model-request",
                "schema_version": 1,
                "model_id": manifest["id"],
                "model_version": manifest["version"],
                "symbol": ticker,
                "timeframe": tf,
                "bars": bars,
                "params": {},
                "meta": {"request_id": "a46-smoke",
                         "source": "build_rsi_divergence_package_v2.py"},
            }
            try:
                resp = run_adapter(req, manifest)
            except Exception:
                continue
            count = sum(1 for s in resp["outputs"]["signal"] if s != 0)
            if count > best_signal_count:
                best_signal_count = count
                best_req = req
                if count >= 2:
                    return best_req
        if best_req is not None and best_signal_count >= 1:
            return best_req
    if best_req is None:
        raise RuntimeError("Kein gueltiger Smoke-Request erzeugbar")
    return best_req


def build_package(package_dir: Path = PACKAGE_DIR):
    package_dir = Path(package_dir)
    _clean_package(package_dir)
    div_params = load_best_params()
    splits, times, per_series = _dataset_rows(package_dir, div_params)
    X_train = np.asarray([row[0] for row in splits["train"]], dtype=float)
    y_train = np.asarray([row[1] for row in splits["train"]], dtype=int)
    W, b, mean, std = _train_softmax(X_train, y_train, seed=42)
    scaler = {"mean": [float(x) for x in mean], "std": [float(x) for x in std]}
    weights_obj = {
        "schema": "rsi_divergence_linear_softmax",
        "classes": ["high(-1)", "neutral(0)", "low(+1)"],
        "weights": [[float(x) for x in row] for row in W.T],
        "bias": [float(x) for x in b],
        "trained_rows": int(len(y_train)),
        "seed": 42,
    }
    artifacts_dir = package_dir / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    weights_path = artifacts_dir / "model_weights.json"
    scaler_path = artifacts_dir / "feature_scaler.json"
    config_path = artifacts_dir / "model_config.json"
    write_json(weights_path, weights_obj)
    write_json(scaler_path, scaler)

    metrics = {}
    for split in ("val", "test", "oot"):
        rows = splits[split]
        if rows:
            X = np.asarray([r[0] for r in rows], dtype=float)
            y = np.asarray([r[1] for r in rows], dtype=int)
            probs = _proba(X, W, b, mean, std)
            pred = probs.argmax(axis=1)
            metrics[split] = {"macro_f1": _macro_f1(y, pred), "rows": int(len(y))}
        else:
            metrics[split] = {"macro_f1": 0.0, "rows": 0}

    parameters_spec = json.loads(json.dumps(PARAMETER_SPECS))
    for key in DEFAULT_PARAMS:
        parameters_spec[key]["default"] = div_params[key]

    total_rows = int(sum(len(v) for v in splits.values()))
    symbols = sorted({ticker for ticker, _tf, _ in per_series})
    feature_list = [
        "div_signal", "div_bull", "div_bear", "div_strength_norm", "div_regular",
        "rsi_norm", "ret1", "ret5", "range_norm", "atr_norm",
        "dist_sma_fast", "dist_sma_slow", "bars_since_sma_cross",
        "sma_spread_atr", "sma_cross_dir",
    ]
    config = {
        "schema_version": "2.0",
        "package_id": MODEL_ID,
        "package_version": MODEL_VERSION,
        "display_name": "RSI-Divergenz Umkehrpunkte (A46, v2)",
        "description": "Kausales Softmax-Linear-Modell auf RSI-Divergenz-, "
                       "SMA-Cross- und Marktfeatures; alle Parameter variabel",
        "created_at": CREATED_AT,
        "data": {
            "feature_pipeline": "runtime/lib/features.py",
            "feature_list": feature_list,
            "feature_count": len(feature_list),
            "label_rule": LABEL_RULE,
            "n_csv": len(per_series),
            "warmup_bars": WARMUP_BARS,
        },
        "default_params": div_params,
        "parameters": parameters_spec,
        "architecture": {
            "type": "linear_softmax",
            "input_dim": len(feature_list),
            "num_classes": 3,
            "output": "softmax over [Extrem-Hoch(-1), Neutral(0), Extrem-Tief(+1)]",
            "runtime": "pure Python standard library",
        },
        "training": {"seed": 42, "rows": total_rows, "optimizer": "full-batch GD",
                     "epochs": 400, "lr": 0.5, "l2": 0.001},
        "reference_metrics": metrics,
    }
    write_json(config_path, config)

    def art(path, role):
        return {"path": path.relative_to(package_dir).as_posix(), "role": role,
                "sha256": sha256_file(path), "bytes": path.stat().st_size}

    splits_meta = {}
    for split in ("train", "val", "test", "oot"):
        ts = times.get(split) or [0]
        splits_meta[split] = {"start": _fmt_ts(min(ts)), "end": _fmt_ts(max(ts))}
    splits_meta["oot"]["symbols"] = list(OOT_TICKERS)

    manifest = {
        "schema": "rhcharting.model",
        "schema_version": 1,
        "id": MODEL_ID,
        "name": "RSI-Divergenz Umkehrpunkte (A46, v2)",
        "version": MODEL_VERSION,
        "provider": "prepareTraining",
        "created_at": CREATED_AT,
        "description": (
            "Kausales RSI-Divergenz-Turning-Point-Modell v2 (A46): alle "
            "Divergenz-/SMA-Parameter zur Laufzeit variierbar, linearer "
            "Softmax-Kopf, 15 kausale Features inkl. SMA-Cross-Kontext, "
            "Schwelle 0.50, Cooldown 5 Bars; 5m/15m/1h."
        ),
        "task": "turning_point",
        "runtime": {
            "kind": "python",
            "python": "3.13",
            "requirements": "runtime/requirements.txt",
            "entrypoint": "runtime/adapter.py",
            "timeout_s": 180,
        },
        "inputs": {
            "columns": ["t", "o", "h", "l", "c", "v"],
            "optional_columns": ["vw"],
            "warmup_bars": WARMUP_BARS,
            "min_bars": MIN_BARS,
            "timeframes": TIMEFRAMES,
            "notes": (
                "t ist Unix-Millisekunden (UTC), Bars aufsteigend/ohne Duplikate. "
                "Fehlt vw, wird Close verwendet. Alle Features inkl. RSI-Divergenz "
                "und SMA-Cross werden kausal im Adapter aus den Request-Params berechnet."
            ),
        },
        "outputs": [
            {"key": "prob_high", "label": "P(Hoch)", "kind": "probability",
             "semantic": "high_probability", "range": [0, 1], "nullable": True,
             "pane": "separate", "style": "line"},
            {"key": "prob_neutral", "label": "P(Neutral)", "kind": "probability",
             "semantic": "neutral_probability", "range": [0, 1], "nullable": True,
             "pane": "separate", "style": "line"},
            {"key": "prob_low", "label": "P(Tief)", "kind": "probability",
             "semantic": "low_probability", "range": [0, 1], "nullable": True,
             "pane": "separate", "style": "line"},
            {"key": "signal", "label": "Signal", "kind": "signal",
             "semantic": "signal", "values": [-1, 0, 1], "nullable": False,
             "pane": "separate", "style": "histogram"},
            {"key": "raw_signal", "label": "Rohsignal", "kind": "signal",
             "semantic": "raw_signal", "values": [-1, 0, 1], "nullable": False,
             "pane": "separate", "style": "histogram"},
            {"key": "confidence", "label": "Konfidenz", "kind": "value",
             "semantic": "confidence", "range": [0, 1], "nullable": True,
             "pane": "separate", "style": "line"},
            {"key": "valid_features", "label": "Features gueltig", "kind": "boolean",
             "semantic": "valid", "nullable": False, "pane": "separate", "style": "line"},
        ],
        "evaluation": {
            "type": "turning_point",
            "label_rule": LABEL_RULE,
            "threshold": 0.5,
            "cooldown_bars": 5,
            "parameters": parameters_spec,
        },
        "training": {
            "symbols": symbols,
            "timeframes": TIMEFRAMES,
            "rows": total_rows,
            "splits": splits_meta,
        },
        "reference_metrics": {
            "val_f1": float(metrics["val"]["macro_f1"]),
            "test_f1": float(metrics["test"]["macro_f1"]),
            "oot_f1": float(metrics["oot"]["macro_f1"]),
            "threshold": 0.5,
            "cooldown_bars": 5,
            "notes": (
                "Macro-F1 auf swing_high_low-Labels; Parameter aus A46-Validierung "
                "(rl_trader/experiments/20261230_a46_rsi_divergence002)."
            ),
        },
        "verification": {
            "smoke_request": "reference/smoke_request.json",
            "smoke_expected": "reference/smoke_expected.json",
            "tolerance": {
                "probability_abs": 0.0001,
                "value_abs": 0.000001,
                "signal_exact": True,
            },
        },
        "artifacts": [
            art(weights_path, "model"),
            art(scaler_path, "scaler"),
            art(config_path, "config"),
        ],
    }
    write_json(package_dir / "model.json", manifest)

    _add_runtime_to_path(package_dir)
    from adapter import run_adapter  # noqa: E402
    smoke_req = _make_smoke_request(package_dir, manifest, div_params)
    write_json(package_dir / "reference" / "smoke_request.json", smoke_req)
    smoke_resp = run_adapter(smoke_req, manifest)
    write_json(package_dir / "reference" / "smoke_expected.json", smoke_resp)
    _clean_package(package_dir)
    _clear_runtime_modules()
    return manifest, smoke_resp


def build_zip(package_dir: Path, zip_path: Path) -> Path:
    package_dir = Path(package_dir)
    zip_path = Path(zip_path)
    _clean_package(package_dir)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=9) as zf:
        for path in sorted(package_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(package_dir).as_posix()
            if ".venv" in rel.split("/") or "__pycache__" in rel.split("/"):
                continue
            arcname = f"{package_dir.name}/{rel}"
            info = zipfile.ZipInfo(arcname, date_time=(2026, 12, 30, 18, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes())
    return zip_path


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Build rsi_divergence_opt v2 package")
    parser.add_argument("--zip", default=str(ZIP_PATH))
    args = parser.parse_args(argv)
    manifest, smoke = build_package(PACKAGE_DIR)
    zip_path = build_zip(PACKAGE_DIR, Path(args.zip))
    print(f"Package gebaut: {PACKAGE_DIR} (id={manifest['id']} v{manifest['version']})")
    print(f"ZIP: {zip_path} ({zip_path.stat().st_size} Bytes), "
          f"smoke_signal_count={sum(1 for s in smoke['outputs']['signal'] if s != 0)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
