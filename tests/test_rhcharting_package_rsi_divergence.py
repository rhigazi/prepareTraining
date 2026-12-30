"""T45.09-T45.11: RHCharting Model Package v1 fuer rsi_divergence_opt."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import build_rsi_divergence_package as pkg_builder  # noqa: E402
import validate_rhcharting_package as validator  # noqa: E402
import verify_rhcharting_e2e as e2e  # noqa: E402

PACKAGE_DIR = pkg_builder.PACKAGE_DIR
ZIP_PATH = REPO / "rhcharting_package" / "rsi_divergence_opt.zip"


@pytest.fixture(scope="module")
def built_package():
    manifest, smoke = pkg_builder.build_package(PACKAGE_DIR)
    zip_path = pkg_builder.build_zip(PACKAGE_DIR, ZIP_PATH)
    return manifest, smoke, zip_path


def _run_adapter(request_path: Path, response_path: Path):
    proc = subprocess.run(
        [sys.executable, "runtime/adapter.py",
         "--request", str(request_path), "--response", str(response_path)],
        cwd=PACKAGE_DIR, capture_output=True, text=True, timeout=120,
    )
    return proc


def test_t45_09_manifest_und_validator_gruen(built_package):
    manifest, smoke, zip_path = built_package
    assert manifest["schema"] == "rhcharting.model"
    assert manifest["schema_version"] == 1
    assert manifest["task"] == "turning_point"
    assert manifest["id"] == "rsi_divergence_opt"
    assert manifest["runtime"]["requirements"] == "runtime/requirements.txt"
    assert "divergence_params" in json.loads(
        (PACKAGE_DIR / "artifacts" / "model_config.json").read_text(encoding="utf-8"))
    errors, warnings, _ = validator.validate_folder(PACKAGE_DIR)
    assert not errors, errors
    errors, warnings, report = validator.validate_zip(zip_path)
    assert not errors, errors
    assert report["files"] >= 8
    assert not any("system_packages" in w for w in warnings)
    assert smoke["bars"] == 300
    assert smoke["outputs"]["valid_features"][0] is False
    assert smoke["outputs"]["prob_high"][0] is None
    assert smoke["outputs"]["signal"][0] == 0


def test_t45_09_smoke_reproduziert_und_parameter_override(built_package, tmp_path):
    manifest, smoke_expected, _ = built_package
    req_path = PACKAGE_DIR / "reference" / "smoke_request.json"
    out1 = tmp_path / "resp1.json"
    out2 = tmp_path / "resp2.json"
    p1 = _run_adapter(req_path, out1)
    p2 = _run_adapter(req_path, out2)
    assert p1.returncode == 0, p1.stderr
    assert p2.returncode == 0, p2.stderr
    # Deterministisch: zwei Laeufe liefern byte-gleiche Response.
    assert out1.read_text(encoding="utf-8") == out2.read_text(encoding="utf-8")
    request = json.loads(req_path.read_text(encoding="utf-8"))
    actual = json.loads(out1.read_text(encoding="utf-8"))
    saved_expected = json.loads(
        (PACKAGE_DIR / "reference" / "smoke_expected.json").read_text(encoding="utf-8"))
    assert actual == saved_expected
    assert validator.validate_response(actual, manifest, request=request) == []
    assert validator.compare_responses(smoke_expected, actual, manifest) == []
    # Parameter-Override threshold/cooldown muss wirken und meta spiegeln.
    override = dict(request)
    override["params"] = {"threshold": 0.6, "cooldown_bars": 10}
    override_path = tmp_path / "override_request.json"
    override_path.write_text(json.dumps(override), encoding="utf-8")
    override_out = tmp_path / "override_resp.json"
    p3 = _run_adapter(override_path, override_out)
    assert p3.returncode == 0, p3.stderr
    resp3 = json.loads(override_out.read_text(encoding="utf-8"))
    assert validator.validate_response(resp3, manifest, request=override) == []
    assert resp3["meta"]["threshold"] == 0.6
    assert resp3["meta"]["cooldown_bars"] == 10
    assert resp3["outputs"] != actual["outputs"]


def test_t45_09_frisches_venv_e2e_gruen(built_package):
    result = e2e.run_e2e(zip_path=ZIP_PATH, keep=False, model="rsi_divergence")
    assert result["ok"] is True
    steps = {name for name, _detail in result["passes"]}
    for needed in ("zip_validate", "fresh_venv_install", "smoke_reproduced",
                   "determinism", "second_dataset_override", "no_package_writes"):
        assert needed in steps, f"E2E-Schritt fehlt: {needed}"


def test_t45_10_keine_nebenwirkungen_und_keine_pycache(built_package):
    snapshot_before = {p.relative_to(PACKAGE_DIR).as_posix(): p.stat().st_size
                       for p in PACKAGE_DIR.rglob("*") if p.is_file()}
    req = PACKAGE_DIR / "reference" / "smoke_request.json"
    out = Path("/tmp/opencode") / "a45_no_side_effect.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    proc = _run_adapter(req, out)
    assert proc.returncode == 0, proc.stderr
    snapshot_after = {p.relative_to(PACKAGE_DIR).as_posix(): p.stat().st_size
                      for p in PACKAGE_DIR.rglob("*") if p.is_file()}
    assert snapshot_before == snapshot_after
    assert not any("__pycache__" in k or k.endswith(".pyc") for k in snapshot_after)


def test_t45_11_keine_absoluten_pfade_oder_secrets_in_paket_und_response(built_package):
    manifest, smoke, _ = built_package
    text = json.dumps(smoke, ensure_ascii=False)
    assert "/content/" not in text and "/tmp/" not in text
    assert "token" not in text.lower()
    for path in PACKAGE_DIR.rglob("*"):
        if path.is_file() and path.suffix in (".json", ".py", ".md", ".txt"):
            content = path.read_text(encoding="utf-8", errors="ignore")
            assert "/content/" not in content, f"absoluter Pfad in {path}"
            assert validator.scan_text_for_leaks(content, str(path)) == []
    errors, _warnings, _report = validator.validate_folder(PACKAGE_DIR)
    assert not errors
