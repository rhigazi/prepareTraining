#!/usr/bin/env python3
"""Local end-to-end verification of the RHCharting model package upload flow.

Reproduces the creator-side part of contract section 11 locally:
  1. build package + raw ZIP (deterministic)
  2. validate ZIP structure, ZIP-bomb limits, manifest, hashes
  3. extract ZIP (staging), create fresh isolated .venv in the model folder,
     pip install -r runtime/requirements.txt
  4. run adapter on reference/smoke_request.json with the venv Python and
     compare against reference/smoke_expected.json within tolerance
  5. run adapter twice with the same input (determinism/no state)
  6. run adapter with a second dataset (MSFT 15m) using default parameters and
     params.threshold / params.cooldown_bars overrides; validate both responses
     against the manifest/output schema
  7. confirm adapter created no __pycache__/state in the package tree

Usage:
    python3 verify_rhcharting_e2e.py [--zip rhcharting_package/turning_point_baseline_opt.zip]
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build_rhcharting_package as builder  # noqa: E402
import build_rsi_divergence_package as builder_rsi  # noqa: E402
import build_rsi_divergence_package_v2 as builder_rsi_v2  # noqa: E402
import validate_rhcharting_package as validator  # noqa: E402

DEFAULT_ZIP = HERE / "rhcharting_package" / "turning_point_baseline_opt.zip"
RAW_SECOND = HERE / "raw_data" / "MSFT_15Min_tool.csv"
RSI_ZIP = HERE / "rhcharting_package" / "rsi_divergence_opt.zip"
RSI_V2_ZIP = HERE / "rhcharting_package" / "rsi_divergence_opt_v2.zip"

BASELINE_IMPORT_CHECK = (
    "import sys, numpy, pandas, sklearn, joblib, talib; "
    "print(sys.version.split()[0], numpy.__version__, pandas.__version__, "
    "sklearn.__version__, joblib.__version__, talib.__version__)"
)
STDLIB_IMPORT_CHECK = (
    "import sys, json, math; print(sys.version.split()[0])"
)


def _work_root():
    preferred = Path("/tmp/opencode")
    if preferred.is_dir():
        return preferred
    return Path(tempfile.gettempdir())


def build_request_from_csv(csv_path, bars=300, symbol="MSFT", timeframe="15m",
                           params=None, include_vw=True):
    raw = pd.read_csv(csv_path)
    raw["t"] = pd.to_datetime(raw["t"], utc=True)
    raw = raw.sort_values("t", kind="mergesort").drop_duplicates("t", keep="last")
    raw = raw.head(bars).reset_index(drop=True)
    if len(raw) < bars:
        raise ValueError(f"Zu wenige Bars in {csv_path}: {len(raw)}")
    rows = []
    for row in raw.itertuples(index=False):
        bar = {
            "t": int(pd.Timestamp(row.t).value // 10**6),
            "o": float(row.o),
            "h": float(row.h),
            "l": float(row.l),
            "c": float(row.c),
            "v": float(row.v),
        }
        if include_vw:
            bar["vw"] = float(row.vw)
        rows.append(bar)
    request = {
        "schema": "rhcharting.model-request",
        "schema_version": 1,
        "model_id": builder.MODEL_ID,
        "model_version": builder.MODEL_VERSION,
        "symbol": symbol,
        "timeframe": timeframe,
        "bars": rows,
        "meta": {"request_id": "e2e-second-msft-15m", "source": "verify_rhcharting_e2e.py"},
    }
    if params is not None:
        request["params"] = params
    return request


def create_fresh_venv(venv_dir):
    """Create a fresh venv; fall back to --without-pip when ensurepip is missing."""
    venv_dir = Path(venv_dir)
    if venv_dir.exists():
        shutil.rmtree(venv_dir)
    proc = subprocess.run(
        [sys.executable, "-m", "venv", str(venv_dir)],
        capture_output=True, text=True,
    )
    python_exe = venv_dir / "bin" / "python"
    if not python_exe.exists():
        python_exe = venv_dir / "Scripts" / "python.exe"
    pip_exe = venv_dir / "bin" / "pip"
    if not pip_exe.exists():
        pip_exe = venv_dir / "Scripts" / "pip.exe"
    method = "venv+pip"
    if proc.returncode != 0 or not python_exe.exists() or not pip_exe.exists():
        if venv_dir.exists():
            shutil.rmtree(venv_dir)
        proc = subprocess.run(
            [sys.executable, "-m", "venv", "--without-pip", str(venv_dir)],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"venv-Erstellung fehlgeschlagen: {proc.stderr.strip()}")
        method = "venv-without-pip+global-pip--python"
    return python_exe, pip_exe if pip_exe.exists() else None, method


def install_requirements(python_exe, pip_exe, package_root, method):
    req = "runtime/requirements.txt"
    if pip_exe is not None:
        cmd = [str(pip_exe), "install", "--disable-pip-version-check", "-q", "-r", req]
    else:
        cmd = [
            sys.executable, "-m", "pip", "--python", str(python_exe),
            "install", "--disable-pip-version-check", "-q", "-r", req,
        ]
    proc = subprocess.run(
        cmd, cwd=package_root, capture_output=True, text=True, timeout=900,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"pip install fehlgeschlagen ({method}): {proc.stderr.strip()[-2000:]}"
        )
    return " ".join(cmd)


def run_adapter(python_exe, package_root, request_path, response_path):
    proc = subprocess.run(
        [
            str(python_exe), "runtime/adapter.py",
            "--request", str(request_path),
            "--response", str(response_path),
        ],
        cwd=package_root, capture_output=True, text=True, timeout=180,
    )
    return proc


def _package_snapshot(root):
    snapshot = {}
    for path in sorted(Path(root).rglob("*")):
        rel = path.relative_to(root).as_posix()
        if rel == ".venv" or rel.startswith(".venv/"):
            continue
        if path.is_file():
            snapshot[rel] = path.stat().st_size
    return snapshot


def run_e2e(zip_path=None, keep=False, work_dir=None, model="baseline"):
    if model == "rsi_divergence":
        active_builder = builder_rsi
        package_dir = builder_rsi.PACKAGE_DIR
        raw_second = RAW_SECOND
        import_check = STDLIB_IMPORT_CHECK
        if zip_path is None:
            zip_path = RSI_ZIP
    elif model == "rsi_divergence_v2":
        active_builder = builder_rsi_v2
        package_dir = builder_rsi_v2.PACKAGE_DIR
        raw_second = RAW_SECOND
        import_check = STDLIB_IMPORT_CHECK
        if zip_path is None:
            zip_path = RSI_V2_ZIP
    else:
        active_builder = builder
        package_dir = builder.DEFAULT_PACKAGE
        raw_second = RAW_SECOND
        import_check = BASELINE_IMPORT_CHECK
        if zip_path is None:
            zip_path = DEFAULT_ZIP
    zip_path = Path(zip_path)
    passes = []
    report = {}

    manifest, expected = active_builder.build_package(package_dir)
    zip_path = active_builder.build_zip(package_dir, zip_path)
    passes.append(("build", f"{zip_path} ({zip_path.stat().st_size} Bytes)"))

    errors, warnings, zip_report = validator.validate_zip(zip_path)
    if errors:
        raise AssertionError(f"ZIP-Validierung fehlgeschlagen: {errors}")
    report["zip"] = zip_report
    passes.append((
        "zip_validate",
        f"files={zip_report['files']} zip={zip_report['zip_bytes']} B "
        f"unpacked={zip_report['uncompressed_bytes']} B ratio={zip_report['ratio']}:1",
    ))

    work = Path(tempfile.mkdtemp(prefix="rhcharting_e2e_", dir=str(work_dir or _work_root())))
    try:
        extracted = work / "extracted"
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(extracted)
        top = zip_report.get("top_folder") or ""
        package_root = extracted / top if top else extracted
        if not (package_root / "model.json").is_file():
            raise AssertionError("Nach dem Entpacken fehlt model.json")
        passes.append(("staging_extract", str(package_root)))

        venv_dir = package_root / ".venv"
        python_exe, pip_exe, method = create_fresh_venv(venv_dir)
        install_cmd = install_requirements(python_exe, pip_exe, package_root, method)
        import_proc = subprocess.run(
            [str(python_exe), "-c", import_check],
            cwd=package_root, capture_output=True, text=True, timeout=120,
        )
        if import_proc.returncode != 0:
            raise AssertionError(
                f"Import im frischen venv fehlgeschlagen: {import_proc.stderr.strip()}"
            )
        passes.append((
            "fresh_venv_install",
            f"{method}: {install_cmd} | imports: {import_proc.stdout.strip()}",
        ))

        with open(package_root / "model.json", encoding="utf-8") as handle:
            pkg_manifest = json.load(handle)
        smoke_request = json.loads(
            (package_root / "reference" / "smoke_request.json").read_text(encoding="utf-8")
        )
        smoke_expected = json.loads(
            (package_root / "reference" / "smoke_expected.json").read_text(encoding="utf-8")
        )

        before_snapshot = _package_snapshot(package_root)

        smoke_actual_path = work / "smoke_actual.json"
        proc = run_adapter(
            python_exe, package_root,
            "reference/smoke_request.json", smoke_actual_path,
        )
        if proc.returncode != 0:
            raise AssertionError(f"Smoke-Lauf fehlgeschlagen: {proc.stderr.strip()}")
        smoke_actual = json.loads(smoke_actual_path.read_text(encoding="utf-8"))
        schema_errors = validator.validate_response(
            smoke_actual, pkg_manifest, request=smoke_request
        )
        if schema_errors:
            raise AssertionError(f"Smoke-Response-Schemafehler: {schema_errors[:5]}")
        cmp_errors = validator.compare_responses(smoke_expected, smoke_actual, pkg_manifest)
        if cmp_errors:
            raise AssertionError(f"Smoke-Toleranzfehler: {cmp_errors[:5]}")
        passes.append(("smoke_reproduced", f"bars={smoke_actual['bars']}"))

        smoke_second_path = work / "smoke_actual_2.json"
        proc = run_adapter(
            python_exe, package_root,
            "reference/smoke_request.json", smoke_second_path,
        )
        if proc.returncode != 0:
            raise AssertionError(f"Zweiter Smoke-Lauf fehlgeschlagen: {proc.stderr.strip()}")
        smoke_second = json.loads(smoke_second_path.read_text(encoding="utf-8"))
        if smoke_second != smoke_actual:
            raise AssertionError("Determinismus verletzt: zwei Läufe liefern andere Responses")
        passes.append(("determinism", "zwei Läufe byte-/wertgleich"))

        second_request = build_request_from_csv(
            raw_second, bars=300, symbol="MSFT", timeframe="15m"
        )
        second_request["model_id"] = active_builder.MODEL_ID
        second_request["model_version"] = active_builder.MODEL_VERSION
        second_default_req = work / "second_default_request.json"
        second_default_req.write_text(json.dumps(second_request), encoding="utf-8")
        second_default_resp = work / "second_default_response.json"
        proc = run_adapter(
            python_exe, package_root, second_default_req, second_default_resp,
        )
        if proc.returncode != 0:
            raise AssertionError(f"Zweiter Dataset-Lauf fehlgeschlagen: {proc.stderr.strip()}")
        second_default = json.loads(second_default_resp.read_text(encoding="utf-8"))
        errors = validator.validate_response(
            second_default, pkg_manifest, request=second_request
        )
        if errors:
            raise AssertionError(f"Zweiter Dataset Response-Schemafehler: {errors[:5]}")

        override_request = dict(second_request)
        override_request["params"] = {"threshold": 0.6, "cooldown_bars": 10}
        override_req_path = work / "second_override_request.json"
        override_req_path.write_text(json.dumps(override_request), encoding="utf-8")
        override_resp_path = work / "second_override_response.json"
        proc = run_adapter(
            python_exe, package_root, override_req_path, override_resp_path,
        )
        if proc.returncode != 0:
            raise AssertionError(f"Override-Lauf fehlgeschlagen: {proc.stderr.strip()}")
        override_response = json.loads(override_resp_path.read_text(encoding="utf-8"))
        errors = validator.validate_response(
            override_response, pkg_manifest, request=override_request
        )
        if errors:
            raise AssertionError(f"Override-Response-Schemafehler: {errors[:5]}")
        if override_response["meta"].get("threshold") != 0.6:
            raise AssertionError("meta.threshold spiegelt Override nicht wider")
        if override_response["meta"].get("cooldown_bars") != 10:
            raise AssertionError("meta.cooldown_bars spiegelt Override nicht wider")
        if override_response["outputs"] == second_default["outputs"]:
            raise AssertionError("Override ändert Signal/Ausgaben nicht")
        passes.append((
            "second_dataset_override",
            f"default_signals={sum(1 for s in second_default['outputs']['signal'] if s != 0)} "
            f"override_signals={sum(1 for s in override_response['outputs']['signal'] if s != 0)}",
        ))

        if model == "rsi_divergence_v2":
            # A46: alle Divergenz-/SMA-Parameter muessen per params wirken.
            variants = [
                ("lookback10_rsi14", {"lookback": 10, "rsi_period": 14}),
                ("lookback100_rsi21", {"lookback": 100, "rsi_period": 21}),
                ("sma20_50", {"sma_fast": 20, "sma_slow": 50}),
            ]
            variant_outputs = {}
            for label, params in variants:
                req = dict(second_request)
                req["params"] = dict(params)
                req_path = work / f"variant_{label}_request.json"
                req_path.write_text(json.dumps(req), encoding="utf-8")
                resp_path = work / f"variant_{label}_response.json"
                proc = run_adapter(python_exe, package_root, req_path, resp_path)
                if proc.returncode != 0:
                    raise AssertionError(
                        f"Parameter-Override {label} fehlgeschlagen: {proc.stderr.strip()}")
                resp = json.loads(resp_path.read_text(encoding="utf-8"))
                errs = validator.validate_response(resp, pkg_manifest, request=req)
                if errs:
                    raise AssertionError(f"Parameter-Override {label} Schemafehler: {errs[:5]}")
                variant_outputs[label] = resp
            if variant_outputs["lookback10_rsi14"]["outputs"] == \
                    variant_outputs["lookback100_rsi21"]["outputs"]:
                raise AssertionError(
                    "lookback/rsi_period-Override aendert Signale/Ausgaben nicht")
            if variant_outputs["lookback10_rsi14"]["outputs"]["signal"] == \
                    variant_outputs["lookback100_rsi21"]["outputs"]["signal"]:
                raise AssertionError("lookback/rsi_period-Override aendert Signale nicht")
            if variant_outputs["sma20_50"]["outputs"] == \
                    variant_outputs["lookback10_rsi14"]["outputs"] and \
                    variant_outputs["sma20_50"]["outputs"] == \
                    variant_outputs["lookback100_rsi21"]["outputs"]:
                raise AssertionError("sma_fast/sma_slow-Override aendert Ausgaben nicht")
            passes.append((
                "divergence_param_overrides",
                f"lookback10_rsi14_signals="
                f"{sum(1 for s in variant_outputs['lookback10_rsi14']['outputs']['signal'] if s != 0)} "
                f"lookback100_rsi21_signals="
                f"{sum(1 for s in variant_outputs['lookback100_rsi21']['outputs']['signal'] if s != 0)}",
            ))

        after_snapshot = _package_snapshot(package_root)
        if before_snapshot != after_snapshot:
            created = sorted(set(after_snapshot) - set(before_snapshot))
            removed = sorted(set(before_snapshot) - set(after_snapshot))
            raise AssertionError(
                f"Adapter hat Paketbaum verändert: created={created} removed={removed}"
            )
        passes.append(("no_package_writes", "Paketbaum vor/nach Lauf identisch"))

        return {
            "ok": True,
            "passes": passes,
            "report": report,
            "smoke_response": smoke_actual,
            "second_default": second_default,
            "second_override": override_response,
            "second_request": second_request,
            "work_dir": str(work),
        }
    finally:
        if not keep:
            shutil.rmtree(work, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local RHCharting package E2E verification")
    parser.add_argument("--zip", default=None)
    parser.add_argument("--model",
                        choices=["baseline", "rsi_divergence", "rsi_divergence_v2"],
                        default="baseline")
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run_e2e(zip_path=args.zip, keep=args.keep, model=args.model)
    except Exception as exc:  # noqa: BLE001
        print(f"E2E FEHLGESCHLAGEN: {exc}", file=sys.stderr)
        return 1
    for step, detail in result["passes"]:
        print(f"PASS {step}: {detail}")
    if args.keep:
        print(f"Arbeitsverzeichnis behalten: {result['work_dir']}")
    print("E2E OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
