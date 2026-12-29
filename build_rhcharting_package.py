#!/usr/bin/env python3
"""Build the RHCharting Model Package v1 for turning_point_baseline_opt.

Reads the frozen winner artifacts of runs/eval_3ways/baseline_opt/best
(base_07) and writes/refreshes the generated files inside
rhcharting_package/turning_point_baseline_opt:

  artifacts/turning_point_mlp.pt   (copy of the checkpoint)
  artifacts/feature_scaler.joblib  (copy of the scaler)
  artifacts/model_weights.npz      (weights extracted losslessly for NumPy inference)
  artifacts/model_config.json      (config/metadata of the package)
  model.json                       (manifest incl. sha256/bytes of all artifacts)
  reference/smoke_request.json     (200 real AAPL 1h bars)
  reference/smoke_expected.json    (response produced by the adapter itself)

Runtime sources (runtime/adapter.py, runtime/lib/*, runtime/requirements.txt)
and README.md are maintained in the repository and left untouched.

Example:
    python3 build_rhcharting_package.py --zip rhcharting_package/turning_point_baseline_opt.zip
"""

import argparse
import hashlib
import io
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import torch

HERE = Path(__file__).resolve().parent
DEFAULT_PACKAGE = HERE / "rhcharting_package" / "turning_point_baseline_opt"
SOURCE_BEST = HERE / "runs" / "eval_3ways" / "baseline_opt" / "best"
SOURCE_RUN = HERE / "runs" / "eval_3ways" / "baseline_opt" / "base_07"
RAW_SMOKE = HERE / "raw_data" / "AAPL_1Hour_tool.csv"

MODEL_ID = "turning_point_baseline_opt"
MODEL_VERSION = "1.0.0"
CREATED_AT = "2026-12-29T09:00:00Z"
WARMUP_BARS = 79
MIN_BARS = 100
SMOKE_BARS = 200
TIMEFRAMES = ["5m", "15m", "1h"]
SYMBOLS = ["AAPL", "AMZN", "DIA", "GOOG", "JNJ", "JPM", "MSFT", "NVDA", "SPCX", "V", "WMT"]
FEATURE_LIST = [
    "feat_body_atr",
    "feat_upper_wick_atr",
    "feat_lower_wick_atr",
    "feat_close_pos_in_candle",
    "feat_dist_sma38_atr",
    "feat_dist_sma80_atr",
    "feat_diff_sma38_80_atr",
    "feat_dist_vwap_atr",
    "feat_sma38_slope",
    "feat_rsi21",
    "feat_rsi21_diff",
    "feat_cross_sma",
    "feat_adx14",
    "feat_stoch_k",
    "feat_stoch_d",
    "feat_rel_volume",
]
LABEL_RULE = {
    "type": "swing_high_low",
    "window_left": 6,
    "window_right": 6,
    "min_move_atr": 1.5,
    "atr_period": 14,
    "future_horizon_bars": 6,
    "conflict_resolution": "larger ATR counter-move wins; tie -> neutral",
}
TRAINING_SPLITS = {
    "train": {
        "rows": 35918,
        "start": "2025-11-21T15:00:00Z",
        "end": "2026-12-01T17:35:00Z",
        "labels": {"-1": 1643, "0": 32583, "1": 1692},
    },
    "val": {
        "rows": 10369,
        "start": "2026-12-01T17:40:00Z",
        "end": "2026-12-14T16:55:00Z",
        "labels": {"-1": 495, "0": 9439, "1": 435},
    },
    "test": {
        "rows": 10321,
        "start": "2026-12-14T17:00:00Z",
        "end": "2026-12-28T20:40:00Z",
        "labels": {"-1": 449, "0": 9405, "1": 467},
    },
    "oot": {
        "symbols": ["AAPL"],
        "rows": 5745,
        "start": "2026-01-20T18:00:00Z",
        "end": "2026-12-28T20:25:00Z",
        "labels": {"-1": 278, "0": 5207, "1": 260},
    },
}


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _load_metrics():
    metrics_path = SOURCE_BEST / "metrics.json"
    if not metrics_path.is_file():
        raise FileNotFoundError(f"Trainingsmetriken fehlen: {metrics_path}")
    return json.loads(metrics_path.read_text(encoding="utf-8"))


def _build_model_config(metrics):
    return {
        "schema_version": "1.0",
        "package_id": MODEL_ID,
        "package_version": MODEL_VERSION,
        "profile": "baseline",
        "strand": "baseline_opt",
        "run_id": "base_07",
        "display_name": "baseline_opt / base_07",
        "description": "Original/Baseline strand: 16 standard feat_* features, swing labels (prepared_data)",
        "created_at": CREATED_AT,
        "source": {
            "eval_dir": "runs/eval_3ways/baseline_opt/best",
            "run_dir": "runs/eval_3ways/baseline_opt/base_07",
            "command_file": "runs/eval_3ways/baseline_opt/base_07/command.txt",
            "training_log": "runs/eval_3ways/baseline_opt/base_07/training_run.log",
        },
        "data": {
            "variant": "prepared_data",
            "input": "OHLCV bars (t,o,h,l,c,v) + optional vw; all features computed in-package",
            "feature_pipeline_key": "baseline",
            "feature_pipeline": "runtime/lib/features.py (self-contained copy of prepareTraining/annotate_extremes)",
            "feature_list": FEATURE_LIST,
            "feature_count": len(FEATURE_LIST),
            "label_rule": LABEL_RULE,
        },
        "architecture": {
            "type": "TurningPointMLP",
            "input_dim": len(FEATURE_LIST),
            "hidden_dims": [128, 64],
            "dropout": 0.35,
            "num_classes": 3,
            "activation": "SiLU",
            "normalization": "BatchNorm1d",
            "output": "softmax over [Extrem-Hoch(-1), Neutral(0), Extrem-Tief(+1)]",
            "runtime": "numpy inference from artifacts/model_weights.npz (eval mode)",
        },
        "training": {
            "seed": 42,
            "epochs": 18,
            "batch_size": 64,
            "learning_rate": 0.0005,
            "weight_decay": 0.0005,
            "dropout": 0.35,
            "hidden_dims": [128, 64],
            "patience": 10,
            "class_weight_power": 0.70,
            "label_smoothing": 0.05,
            "use_move_atr_weighting": True,
            "train_frac": 0.70,
            "val_frac": 0.15,
            "purge_minutes": 0.0,
            "out_of_tickers": ["AAPL"],
        },
        "post_processing": {
            "threshold": 0.5,
            "cooldown_bars": 5,
            "nms": "suppress_signal_clusters: keep strongest signal per class, enforce cooldown bars",
            "raw_signal_cooldown_bars": 1,
        },
        "class_mapping": {"0": -1, "1": 0, "2": 1},
        "reference_metrics": {
            "trial": metrics.get("trial", "base_07"),
            "score": metrics.get("score"),
            "val_f1": 0.411,
            "test_f1": 0.412,
            "oot_f1": 0.441,
            "threshold": 0.5,
            "cooldown_bars": 5,
            "hit_rate_bull": metrics.get("global", {}).get("hit_rate_bull"),
            "hit_rate_bear": metrics.get("global", {}).get("hit_rate_bear"),
            "hit_avg": metrics.get("global", {}).get("hit_avg"),
            "extra_rate": metrics.get("global", {}).get("extra_rate"),
            "mean_atr_dist": metrics.get("global", {}).get("mean_atr_dist"),
            "atr_quality": metrics.get("global", {}).get("atr_quality"),
            "signals": metrics.get("global", {}).get("model_sigs"),
            "extra_signals": metrics.get("global", {}).get("extra"),
        },
        "training_data": {
            "prepared_rows": 62353,
            "splits": TRAINING_SPLITS,
        },
        "weights": {
            "artifact": "artifacts/model_weights.npz",
            "source_checkpoint": "artifacts/turning_point_mlp.pt",
            "lossless_extraction": True,
        },
    }


def _build_manifest(metrics, artifacts):
    return {
        "schema": "rhcharting.model",
        "schema_version": 1,
        "id": MODEL_ID,
        "name": "Turning Point Baseline (MLP)",
        "version": MODEL_VERSION,
        "provider": "prepareTraining",
        "created_at": CREATED_AT,
        "description": (
            "MLP-Turning-Point-Indikator (baseline_opt/base_07), 16 ATR-normierte Features, "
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
                "Fehlt vw (oder ist null), wird Close als VWAP verwendet. "
                "Alle 16 Features werden im Adapter ausschließlich kausal aus OHLCV berechnet."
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
            {"key": "valid_features", "label": "Features gültig", "kind": "boolean",
             "semantic": "valid", "nullable": False,
             "pane": "separate", "style": "line"},
        ],
        "evaluation": {
            "type": "turning_point",
            "label_rule": LABEL_RULE,
            "threshold": 0.5,
            "cooldown_bars": 5,
            "parameters": {
                "threshold": {"min": 0.4, "max": 0.7, "step": 0.05},
                "cooldown_bars": {"min": 1, "max": 20},
            },
        },
        "training": {
            "symbols": SYMBOLS,
            "timeframes": TIMEFRAMES,
            "rows": 62353,
            "splits": TRAINING_SPLITS,
        },
        "reference_metrics": {
            "val_f1": 0.411,
            "test_f1": 0.412,
            "oot_f1": 0.441,
            "threshold": 0.5,
            "cooldown_bars": 5,
            "hit_avg": metrics.get("global", {}).get("hit_avg"),
            "extra_rate": metrics.get("global", {}).get("extra_rate"),
            "signals": metrics.get("global", {}).get("model_sigs"),
            "notes": "Referenzlauf base_07 (baseline_opt) mit Threshold 0.50 / Cooldown 5.",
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
        "artifacts": artifacts,
    }


def _build_smoke_request():
    if not RAW_SMOKE.is_file():
        raise FileNotFoundError(f"Rohdaten für Smoke-Request fehlen: {RAW_SMOKE}")
    raw = pd.read_csv(RAW_SMOKE)
    raw["t"] = pd.to_datetime(raw["t"], utc=True)
    raw = raw.sort_values("t", kind="mergesort").drop_duplicates("t", keep="last")
    raw = raw.head(SMOKE_BARS).reset_index(drop=True)
    if len(raw) < SMOKE_BARS:
        raise ValueError(f"Zu wenige Rohdaten-Bars: {len(raw)}")
    bars = []
    for row in raw.itertuples(index=False):
        ts_ms = int(pd.Timestamp(row.t).value // 10**6)
        bars.append({
            "t": ts_ms,
            "o": float(row.o),
            "h": float(row.h),
            "l": float(row.l),
            "c": float(row.c),
            "v": float(row.v),
            "vw": float(row.vw),
        })
    return {
        "schema": "rhcharting.model-request",
        "schema_version": 1,
        "model_id": MODEL_ID,
        "model_version": MODEL_VERSION,
        "symbol": "AAPL",
        "timeframe": "1h",
        "bars": bars,
        "params": {"threshold": 0.5, "cooldown_bars": 5},
        "meta": {
            "request_id": "smoke-turning-point-baseline-opt-v1",
            "source": "prepareTraining/build_rhcharting_package.py",
            "dataset": "raw_data/AAPL_1Hour_tool.csv[0:200]",
        },
    }


def _save_npz_deterministic(out_npz, arrays):
    """Write an .npz with fixed timestamps (byte-identical rebuilds)."""
    with zipfile.ZipFile(out_npz, "w", compression=zipfile.ZIP_STORED) as zf:
        for name in sorted(arrays):
            buffer = io.BytesIO()
            np.lib.format.write_array(
                buffer, np.ascontiguousarray(arrays[name]), allow_pickle=False
            )
            info = zipfile.ZipInfo(f"{name}.npy", date_time=(2026, 12, 29, 0, 0, 0))
            info.external_attr = 0o644 << 16
            zf.writestr(info, buffer.getvalue())


def _extract_weights(checkpoint_path, out_npz):
    ckpt = torch.load(checkpoint_path, map_location="cpu")
    feature_cols = list(ckpt["feature_cols"])
    if feature_cols != FEATURE_LIST:
        raise ValueError("Checkpoint feature_cols weicht von der Paket-Feature-Liste ab")
    state = ckpt["model_state_dict"]
    arrays = {name: tensor.detach().cpu().numpy() for name, tensor in state.items()}
    _save_npz_deterministic(out_npz, arrays)
    return ckpt


def _clean_generated_caches(output_dir):
    for cache in sorted(Path(output_dir).rglob("__pycache__"), reverse=True):
        if cache.is_dir():
            shutil.rmtree(cache)
    for pyc in Path(output_dir).rglob("*.pyc"):
        pyc.unlink()


def _validate_smoke(smoke_request, expected):
    bars = smoke_request["bars"]
    outputs = expected["outputs"]
    n = len(bars)
    if expected.get("bars") != n:
        raise ValueError("Smoke-Response bars-Länge stimmt nicht")
    valid = outputs["valid_features"]
    if valid[:WARMUP_BARS] != [False] * WARMUP_BARS:
        raise ValueError("Smoke-Response: Warmup-Bars sind nicht alle ungültig")
    if not valid[WARMUP_BARS]:
        raise ValueError("Smoke-Response: erster Bar nach Warmup ist nicht gültig")
    if any(outputs["prob_high"][i] is not None for i in range(WARMUP_BARS)):
        raise ValueError("Smoke-Response: prob_high im Warmup nicht null")
    signals = outputs["signal"]
    if not any(s != 0 for s in signals):
        raise ValueError("Smoke-Request enthält kein Nicht-Neutral-Signal")
    if len(signals) != n or len(outputs["valid_features"]) != n:
        raise ValueError("Smoke-Response: Listenlänge passt nicht zu bars")


def build_package(output_dir=DEFAULT_PACKAGE):
    output_dir = Path(output_dir)
    runtime = output_dir / "runtime"
    for required in (
        runtime / "adapter.py",
        runtime / "requirements.txt",
        runtime / "lib" / "features.py",
        runtime / "lib" / "model.py",
        runtime / "lib" / "postproc.py",
        output_dir / "README.md",
    ):
        if not required.is_file():
            raise FileNotFoundError(
                f"Runtime-Quelle fehlt im Paket: {required} "
                "(runtime/ und README.md werden im Repo gepflegt)"
            )

    metrics = _load_metrics()
    artifacts_dir = output_dir / "artifacts"
    reference_dir = output_dir / "reference"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    reference_dir.mkdir(parents=True, exist_ok=True)

    ckpt_dst = artifacts_dir / "turning_point_mlp.pt"
    scaler_dst = artifacts_dir / "feature_scaler.joblib"
    config_dst = artifacts_dir / "model_config.json"
    weights_dst = artifacts_dir / "model_weights.npz"

    shutil.copyfile(SOURCE_BEST / "turning_point_mlp.pt", ckpt_dst)
    shutil.copyfile(SOURCE_BEST / "feature_scaler.joblib", scaler_dst)
    _extract_weights(SOURCE_BEST / "turning_point_mlp.pt", weights_dst)
    write_json(config_dst, _build_model_config(metrics))

    artifacts = []
    for path, role in (
        (ckpt_dst, "checkpoint"),
        (scaler_dst, "scaler"),
        (config_dst, "config"),
        (weights_dst, "weights"),
    ):
        rel = path.relative_to(output_dir).as_posix()
        artifacts.append({
            "path": rel,
            "role": role,
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
        })

    manifest = _build_manifest(metrics, artifacts)
    write_json(output_dir / "model.json", manifest)

    smoke_request = _build_smoke_request()
    smoke_request_path = reference_dir / "smoke_request.json"
    smoke_expected_path = reference_dir / "smoke_expected.json"
    write_json(smoke_request_path, smoke_request)

    proc = subprocess.run(
        [
            sys.executable,
            str(runtime / "adapter.py"),
            "--request",
            str(smoke_request_path),
            "--response",
            str(smoke_expected_path),
        ],
        cwd=output_dir,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Adapter-Smoke-Lauf fehlgeschlagen: {proc.stderr.strip()}")
    expected = json.loads(smoke_expected_path.read_text(encoding="utf-8"))
    _validate_smoke(smoke_request, expected)
    _clean_generated_caches(output_dir)

    return manifest, expected


FORBIDDEN_ZIP_PARTS = {"__pycache__", ".venv", ".git", ".pytest_cache"}


def build_zip(output_dir, zip_path):
    output_dir = Path(output_dir).resolve()
    zip_path = Path(zip_path)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    files = []
    for path in sorted(output_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(output_dir)
        if any(part in FORBIDDEN_ZIP_PARTS for part in rel.parts):
            continue
        if path.suffix in (".pyc", ".pyo") or path.name == ".DS_Store":
            continue
        files.append((rel, path))
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, path in files:
            arcname = (Path(output_dir.name) / rel).as_posix()
            info = zipfile.ZipInfo(arcname, date_time=(2026, 12, 29, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes())
    return zip_path


def main():
    parser = argparse.ArgumentParser(description="Build RHCharting model package v1")
    parser.add_argument("--output-dir", default=str(DEFAULT_PACKAGE))
    parser.add_argument("--zip", dest="zip_path", default=None)
    args = parser.parse_args()
    manifest, expected = build_package(args.output_dir)
    print(
        f"Paket gebaut: {args.output_dir} | id={manifest['id']} v{manifest['version']} | "
        f"artifacts={len(manifest['artifacts'])} | bars={expected['bars']} | "
        f"signals={sum(1 for s in expected['outputs']['signal'] if s != 0)}"
    )
    if args.zip_path:
        path = build_zip(args.output_dir, args.zip_path)
        print(f"ZIP geschrieben: {path}")


if __name__ == "__main__":
    main()
