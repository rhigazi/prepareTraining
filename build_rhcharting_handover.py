#!/usr/bin/env python3
"""Build the RHCharting handover/test package (one ZIP to send to testers).

Output (default):
    rhcharting_turning_point_baseline_opt_v1.0.0_handover.zip

Contents of the handover ZIP (top-level folder
``rhcharting_turning_point_baseline_opt_v1.0.0/``):
  * turning_point_baseline_opt.zip   raw model package ZIP for RHCharting upload
  * README_UEBERGABE.md              test instructions (docs/rhcharting-uebergabe-testpaket.md)
  * validate_rhcharting_package.py   standalone stdlib validator
  * testdata/                        MSFT 15m request/expected vectors (default + override)
  * CHECKSUMS.sha256                 SHA-256 of every file

The script is deterministic (fixed timestamps) and validates the model ZIP,
test vectors and handover ZIP before finishing.
"""

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build_rhcharting_package as builder  # noqa: E402
import validate_rhcharting_package as validator  # noqa: E402
import verify_rhcharting_e2e as e2e  # noqa: E402

DEFAULT_OUTPUT = HERE / "rhcharting_turning_point_baseline_opt_v1.0.0_handover.zip"
HANDOVER_NAME = "rhcharting_turning_point_baseline_opt_v1.0.0"
README_TEMPLATE = HERE / "docs" / "rhcharting-uebergabe-testpaket.md"
VALIDATOR_SCRIPT = HERE / "validate_rhcharting_package.py"


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _run_adapter(python_exe, package_root, request, response_path, work_dir, name):
    req_path = work_dir / f"{name}_request_tmp.json"
    _write_json(req_path, request)
    proc = e2e.run_adapter(python_exe, package_root, req_path, response_path)
    if proc.returncode != 0:
        raise RuntimeError(f"Adapter-Lauf {name} fehlgeschlagen: {proc.stderr.strip()}")
    return json.loads(Path(response_path).read_text(encoding="utf-8"))


def _build_zip(source_dir, top_name, zip_path):
    zip_path = Path(zip_path)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    files = []
    for path in sorted(Path(source_dir).rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(source_dir)
        if any(part in {"__pycache__", ".venv", ".git", ".pytest_cache"} for part in rel.parts):
            continue
        if path.suffix in (".pyc", ".pyo") or path.name == ".DS_Store":
            continue
        files.append((rel, path))
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel, path in files:
            arcname = (Path(top_name) / rel).as_posix()
            info = zipfile.ZipInfo(arcname, date_time=(2026, 12, 29, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes())
    return zip_path


def build_handover(output_path=DEFAULT_OUTPUT):
    output_path = Path(output_path)
    for required in (README_TEMPLATE, VALIDATOR_SCRIPT):
        if not required.is_file():
            raise FileNotFoundError(f"Handover-Quelle fehlt: {required}")

    manifest, _expected = builder.build_package(builder.DEFAULT_PACKAGE)
    work = Path(tempfile.mkdtemp(prefix="rhcharting_handover_", dir="/tmp/opencode"))
    try:
        stage = work / HANDOVER_NAME
        stage.mkdir(parents=True, exist_ok=True)

        model_zip = builder.build_zip(
            builder.DEFAULT_PACKAGE, stage / "turning_point_baseline_opt.zip"
        )
        errors, _warnings, zip_report = validator.validate_zip(model_zip)
        if errors:
            raise AssertionError(f"Modell-ZIP ungültig: {errors}")
        shutil.copyfile(VALIDATOR_SCRIPT, stage / "validate_rhcharting_package.py")
        shutil.copyfile(README_TEMPLATE, stage / "README_UEBERGABE.md")

        testdata = stage / "testdata"
        testdata.mkdir()
        base_request = e2e.build_request_from_csv(
            e2e.RAW_SECOND, bars=300, symbol="MSFT", timeframe="15m"
        )
        override_request = json.loads(json.dumps(base_request))
        override_request["params"] = {"threshold": 0.6, "cooldown_bars": 10}
        cases = [
            ("default", base_request, "msft_15m_300bars_request_default.json",
             "msft_15m_300bars_expected_default.json", 29, 16, 13),
            ("override", override_request,
             "msft_15m_300bars_request_override_threshold06_cooldown10.json",
             "msft_15m_300bars_expected_override_threshold06_cooldown10.json",
             17, 10, 7),
        ]
        summary = {}
        for name, request, req_name, exp_name, n_signals, n_high, n_low in cases:
            req_path = testdata / req_name
            _write_json(req_path, request)
            response = _run_adapter(
                sys.executable,
                builder.DEFAULT_PACKAGE,
                request,
                stage / f"{name}_tmp_response.json",
                work,
                name,
            )
            schema_errors = validator.validate_response(
                response, manifest, request=request
            )
            if schema_errors:
                raise AssertionError(f"Testvektor {name} schemafehlerhaft: {schema_errors[:5]}")
            outputs = response["outputs"]
            signal = outputs["signal"]
            counts = (
                sum(1 for s in signal if s != 0),
                signal.count(-1),
                signal.count(1),
            )
            if counts != (n_signals, n_high, n_low):
                raise AssertionError(
                    f"Testvektor {name}: Signalzahlen {counts} != "
                    f"{(n_signals, n_high, n_low)}"
                )
            _write_json(testdata / exp_name, response)
            summary[name] = {
                "bars": response["bars"],
                "valid": sum(outputs["valid_features"]),
                "signals": counts[0],
                "high": counts[1],
                "low": counts[2],
                "meta": response["meta"],
            }
        # remove temporary adapter outputs from the staging root
        for leftover in stage.glob("*_tmp_response.json"):
            leftover.unlink()

        # CHECKSUMS.sha256 over every staged file (except itself)
        lines = []
        for path in sorted(stage.rglob("*")):
            if path.is_file() and path.name != "CHECKSUMS.sha256":
                rel = path.relative_to(stage).as_posix()
                lines.append(f"{_sha256(path)}  {rel}")
        (stage / "CHECKSUMS.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")

        handover_zip = _build_zip(stage, HANDOVER_NAME, output_path)

        # smoke validation of the handover ZIP itself
        with zipfile.ZipFile(handover_zip) as zf:
            names = zf.namelist()
            bad = zf.testzip()
            if bad is not None:
                raise AssertionError(f"Handover-ZIP defekt: {bad}")
        if not all(n.startswith(HANDOVER_NAME + "/") for n in names):
            raise AssertionError("Handover-ZIP enthält Dateien außerhalb des Top-Level-Ordners")
        for required_name in (
            "turning_point_baseline_opt.zip",
            "README_UEBERGABE.md",
            "validate_rhcharting_package.py",
            "CHECKSUMS.sha256",
            "testdata/msft_15m_300bars_request_default.json",
            "testdata/msft_15m_300bars_expected_default.json",
        ):
            if f"{HANDOVER_NAME}/{required_name}" not in names:
                raise AssertionError(f"Handover-ZIP fehlt {required_name}")

        return {
            "path": str(handover_zip),
            "bytes": handover_zip.stat().st_size,
            "sha256": _sha256(handover_zip),
            "model_zip": {
                "bytes": model_zip.stat().st_size,
                "sha256": _sha256(model_zip),
                "report": zip_report,
            },
            "testdata": summary,
            "files": sorted(names),
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build RHCharting handover/test ZIP")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args(argv)
    result = build_handover(args.output)
    print(f"Handover-Paket: {result['path']}")
    print(f"  Größe: {result['bytes']} B | SHA-256: {result['sha256']}")
    print(
        "  Modell-ZIP: "
        f"{result['model_zip']['bytes']} B | SHA-256: {result['model_zip']['sha256']} | "
        f"entpackt {result['model_zip']['report']['uncompressed_bytes']} B "
        f"Ratio {result['model_zip']['report']['ratio']}:1"
    )
    for name, info in result["testdata"].items():
        print(
            f"  Testvektor {name}: bars={info['bars']} valid={info['valid']} "
            f"signals={info['signals']} high={info['high']} low={info['low']} meta={info['meta']}"
        )
    print(f"  Dateien im Handover-ZIP: {len(result['files'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
