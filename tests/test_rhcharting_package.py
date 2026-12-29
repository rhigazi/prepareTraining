"""Tests for A43/A44: RHCharting Model Package v1 (turning_point_baseline_opt).

T43.01-T43.10: package structure, manifest, adapter, smoke test, determinism,
warmup, parameter overrides, vw fallback, side-effect review, ZIP cleanliness.
T44.01-T44.12: integration conformity to contract section 11 (raw ZIP upload,
ZIP-bomb limits, fresh venv install + smoke, second dataset with overrides,
response schema validation, warmup in installed package, no leaks).
"""

import ast
import copy
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import build_rhcharting_package as builder  # noqa: E402
import validate_rhcharting_package as validator  # noqa: E402
import verify_rhcharting_e2e as e2e  # noqa: E402

PKG = ROOT / "rhcharting_package" / "turning_point_baseline_opt"
ADAPTER = PKG / "runtime" / "adapter.py"
MANIFEST = json.loads((PKG / "model.json").read_text(encoding="utf-8"))
SMOKE_REQ = json.loads((PKG / "reference" / "smoke_request.json").read_text(encoding="utf-8"))
SMOKE_EXPECTED = json.loads(
    (PKG / "reference" / "smoke_expected.json").read_text(encoding="utf-8")
)
WARMUP = int(MANIFEST["inputs"]["warmup_bars"])
MIN_BARS = int(MANIFEST["inputs"]["min_bars"])


def _run(adapter_python, request_obj, tmp_path, name="response.json", package=PKG):
    req_path = tmp_path / f"{name}.request.json"
    resp_path = tmp_path / name
    req_path.write_text(json.dumps(request_obj), encoding="utf-8")
    proc = subprocess.run(
        [
            str(adapter_python), str(package / "runtime" / "adapter.py"),
            "--request", str(req_path), "--response", str(resp_path),
        ],
        cwd=package, capture_output=True, text=True, timeout=180,
    )
    parsed = None
    if resp_path.exists():
        parsed = json.loads(resp_path.read_text(encoding="utf-8"))
    return proc, resp_path, parsed


def _run_file(adapter_python, request_path, response_path, package=PKG):
    return subprocess.run(
        [
            str(adapter_python), str(package / "runtime" / "adapter.py"),
            "--request", str(request_path), "--response", str(response_path),
        ],
        cwd=package, capture_output=True, text=True, timeout=180,
    )


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _tree_snapshot(root, skip=(".venv",)):
    snap = {}
    root = Path(root)
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if any(rel == s or rel.startswith(s + "/") for s in skip):
            continue
        if path.is_file():
            snap[rel] = _sha256(path)
    return snap


def _static_network_imports(root):
    forbidden = {
        "socket", "urllib", "http", "requests", "httpx", "ftplib", "smtplib",
        "telnetlib", "subprocess", "ssl", "websocket", "paramiko",
    }
    found = []
    for path in sorted(Path(root).rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in forbidden:
                        found.append((path.name, alias.name))
            elif isinstance(node, ast.ImportFrom):
                module = (node.module or "").split(".")[0]
                if module in forbidden:
                    found.append((path.name, module))
    return found


def _write_zip(path, entries):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return path


@pytest.fixture(scope="module")
def smoke_run(tmp_path_factory):
    work = tmp_path_factory.mktemp("smoke")
    proc, resp_path, parsed = _run(sys.executable, SMOKE_REQ, work, "smoke.json")
    return {"proc": proc, "path": resp_path, "response": parsed, "work": work}


@pytest.fixture(scope="session")
def fresh_venv_e2e(tmp_path_factory):
    work = tmp_path_factory.mktemp("e2e")
    zip_path = work / "turning_point_baseline_opt.zip"
    return e2e.run_e2e(zip_path=zip_path)


# --------------------------------------------------------------------------- #
# A43 — T43.01 .. T43.10
# --------------------------------------------------------------------------- #
def test_t43_01_manifest_contract_and_paths():
    errors, _warnings, report = validator.validate_folder(PKG)
    assert errors == []
    assert MANIFEST["schema"] == "rhcharting.model"
    assert MANIFEST["schema_version"] == 1
    assert MANIFEST["id"] == "turning_point_baseline_opt"
    assert MANIFEST["version"] == "1.0.1"
    assert MANIFEST["version"] != "1.0.0"
    assert SMOKE_REQ["model_version"] == MANIFEST["version"]
    assert SMOKE_EXPECTED["model_version"] == MANIFEST["version"]
    assert MANIFEST["task"] == "turning_point"
    assert report["manifest_id"] == MANIFEST["id"]
    for artifact in MANIFEST["artifacts"]:
        assert validator.safe_rel_path(artifact["path"])
        assert (PKG / artifact["path"]).resolve().is_relative_to(PKG.resolve())
    assert MANIFEST["runtime"]["kind"] == "python"
    assert MANIFEST["runtime"]["python"].startswith("3.13")
    assert not MANIFEST["runtime"].get("system_packages")


def test_t43_02_artifact_hashes_and_sizes():
    assert len(MANIFEST["artifacts"]) >= 3
    roles = {a["role"] for a in MANIFEST["artifacts"]}
    assert {"checkpoint", "scaler", "config", "weights"} <= roles
    for artifact in MANIFEST["artifacts"]:
        path = PKG / artifact["path"]
        assert path.is_file(), artifact["path"]
        assert path.stat().st_size == artifact["bytes"]
        assert _sha256(path) == artifact["sha256"]


def test_t43_03_adapter_reproduces_smoke_expected(smoke_run):
    assert smoke_run["proc"].returncode == 0, smoke_run["proc"].stderr
    assert smoke_run["path"].is_file()
    response = smoke_run["response"]
    assert validator.validate_response(response, MANIFEST, request=SMOKE_REQ) == []
    assert validator.compare_responses(SMOKE_EXPECTED, response, MANIFEST) == []
    assert response["bars"] == len(SMOKE_REQ["bars"])
    assert len(SMOKE_REQ["bars"]) >= WARMUP + 50
    assert any(s != 0 for s in SMOKE_EXPECTED["outputs"]["signal"])
    assert validator.validate_response(SMOKE_EXPECTED, MANIFEST, request=SMOKE_REQ) == []


def test_t43_04_warmup_invalid_then_valid_probabilities(smoke_run):
    outputs = smoke_run["response"]["outputs"]
    for i in range(WARMUP):
        assert outputs["valid_features"][i] is False
        for key in ("prob_high", "prob_neutral", "prob_low", "confidence"):
            assert outputs[key][i] is None
        assert outputs["signal"][i] == 0
        assert outputs["raw_signal"][i] == 0
    assert outputs["valid_features"][WARMUP] is True
    for i in range(WARMUP, len(outputs["valid_features"])):
        assert outputs["valid_features"][i] is True
        probs = [outputs[k][i] for k in ("prob_high", "prob_neutral", "prob_low")]
        assert all(0.0 <= p <= 1.0 for p in probs)
        assert abs(sum(probs) - 1.0) <= 1e-4
        assert outputs["confidence"][i] == pytest.approx(max(probs), abs=1e-6)
        assert outputs["signal"][i] in (-1, 0, 1)
        assert outputs["raw_signal"][i] in (-1, 0, 1)


def test_t43_05_too_few_bars_fails_without_response(tmp_path):
    too_short = copy.deepcopy(SMOKE_REQ)
    too_short["bars"] = too_short["bars"][: MIN_BARS - 1]
    proc, resp_path, parsed = _run(sys.executable, too_short, tmp_path, "short.json")
    assert proc.returncode != 0
    assert proc.stderr.strip()
    assert parsed is None
    assert not resp_path.exists()


def test_t43_06_deterministic_identical_output(smoke_run, tmp_path):
    proc2, path2, parsed2 = _run(sys.executable, SMOKE_REQ, tmp_path, "second.json")
    assert proc2.returncode == 0, proc2.stderr
    assert parsed2 == smoke_run["response"]
    assert path2.read_bytes() == smoke_run["path"].read_bytes()


def test_t43_07_parameter_overrides_threshold_and_cooldown(smoke_run, tmp_path):
    default = smoke_run["response"]
    cooldown_one_req = copy.deepcopy(SMOKE_REQ)
    cooldown_one_req["params"] = {"threshold": 0.5, "cooldown_bars": 1}
    proc, _path, resp = _run(sys.executable, cooldown_one_req, tmp_path, "cd1.json")
    assert proc.returncode == 0, proc.stderr
    assert resp["meta"]["threshold"] == 0.5
    assert resp["meta"]["cooldown_bars"] == 1
    assert resp["outputs"]["signal"] == resp["outputs"]["raw_signal"]
    assert resp["outputs"]["signal"] != default["outputs"]["signal"]

    threshold_req = copy.deepcopy(SMOKE_REQ)
    threshold_req["params"] = {"threshold": 0.6, "cooldown_bars": 1}
    proc, _path, resp6 = _run(sys.executable, threshold_req, tmp_path, "th06.json")
    assert proc.returncode == 0, proc.stderr
    assert resp6["meta"]["threshold"] == 0.6
    assert resp6["meta"]["cooldown_bars"] == 1
    assert resp6["outputs"]["raw_signal"] != resp["outputs"]["raw_signal"]

    unknown_req = copy.deepcopy(SMOKE_REQ)
    unknown_req["params"] = {"threshold": 0.5, "cooldown_bars": 5, "unbekannt": 123}
    proc, _path, resp_unknown = _run(sys.executable, unknown_req, tmp_path, "unknown.json")
    assert proc.returncode == 0, proc.stderr
    assert any("unbekannt" in w for w in resp_unknown["warnings"])


def test_t43_08_request_without_vw_uses_close(smoke_run, tmp_path):
    no_vw = copy.deepcopy(SMOKE_REQ)
    for bar in no_vw["bars"]:
        bar.pop("vw", None)
    proc, _path, resp = _run(sys.executable, no_vw, tmp_path, "novw.json")
    assert proc.returncode == 0, proc.stderr
    assert resp["meta"]["vw_source"] == "close_fallback"
    assert any("vw" in w.lower() for w in resp["warnings"])
    assert validator.validate_response(resp, MANIFEST, request=no_vw) == []
    assert resp["outputs"]["valid_features"] == smoke_run["response"]["outputs"]["valid_features"]
    assert resp["outputs"]["prob_high"] != smoke_run["response"]["outputs"]["prob_high"]


def test_t43_09_no_network_no_foreign_writes_review():
    runtime = PKG / "runtime"
    assert _static_network_imports(runtime) == []
    adapter_tree = ast.parse(ADAPTER.read_text(encoding="utf-8"))
    write_calls = []
    open_calls = []
    for node in ast.walk(adapter_tree):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr in (
                "write_text", "write_bytes", "write", "mkdir", "makedirs", "unlink",
                "remove", "rename", "replace",
            ):
                write_calls.append(func.attr)
            if isinstance(func, ast.Name) and func.id == "open":
                open_calls.append(node)
    assert write_calls.count("write_text") == 1
    assert set(write_calls) <= {"write_text"}
    for lib_file in sorted((runtime / "lib").glob("*.py")):
        text = lib_file.read_text(encoding="utf-8")
        assert "write_text" not in text and "write_bytes" not in text
        assert "open(" not in text
    assert not list(PKG.rglob("__pycache__"))
    assert not list(PKG.rglob("*.pyc"))


def test_t43_10_zip_clean_and_neighbor_verify(tmp_path):
    zip_path = builder.build_zip(PKG, tmp_path / "test_t43_10_package.zip")
    errors, _warnings, report = validator.validate_zip(zip_path)
    assert errors == []
    names = zipfile.ZipFile(zip_path).namelist()
    assert all(n.startswith("turning_point_baseline_opt/") for n in names)
    assert sum(1 for n in names if n.endswith("/model.json")) == 1
    assert not any("__pycache__" in n or n.endswith(".pyc") or ".venv" in n for n in names)
    assert report["top_folder"] == "turning_point_baseline_opt"
    assert report["zip_bytes"] <= validator.MAX_ZIP_BYTES
    assert report["uncompressed_bytes"] <= validator.MAX_UNCOMPRESSED_BYTES
    assert report["ratio"] <= validator.MAX_COMPRESSION_RATIO
    # Neighbor tests: run the directly related app suite (green in this repo);
    # the full tools/tests suite has two documented pre-existing failures that
    # are unrelated to the package (see A43 result notes).
    neighbor = subprocess.run(
        [sys.executable, "-m", "pytest", "app/tests", "-q"],
        cwd=ROOT, capture_output=True, text=True, timeout=180,
    )
    assert neighbor.returncode == 0, neighbor.stdout[-2000:] + neighbor.stderr[-1000:]


# --------------------------------------------------------------------------- #
# A44 — T44.01 .. T44.12
# --------------------------------------------------------------------------- #
def test_t44_01_zip_structure_upload_conformity(tmp_path):
    zip_path = builder.build_zip(PKG, tmp_path / "pkg.zip")
    errors, _warnings, report = validator.validate_zip(zip_path)
    assert errors == []
    assert report["kind"] == "zip"
    assert report["top_folder"] == "turning_point_baseline_opt"
    names = zipfile.ZipFile(zip_path).namelist()
    assert all(validator.safe_rel_path(n) for n in names)
    assert sum(1 for n in names if n.endswith("/model.json")) == 1
    assert not any(part in validator.FORBIDDEN_PARTS for n in names for part in Path(n).parts)
    assert report["zip_bytes"] <= validator.MAX_ZIP_BYTES

    # validator must reject unsafe ZIPs
    bad_abs = _write_zip(tmp_path / "abs.zip", {"/abs/model.json": "{}"})
    assert any("unsicherer/absoluter Pfad" in e for e in validator.validate_zip(bad_abs)[0])
    bad_traversal = _write_zip(tmp_path / "trav.zip", {"../evil/model.json": "{}"})
    assert any("unsicherer/absoluter Pfad" in e for e in validator.validate_zip(bad_traversal)[0])
    bad_cache = _write_zip(
        tmp_path / "cache.zip",
        {"pkg/model.json": "{}", "pkg/runtime/__pycache__/x.pyc": b"x"},
    )
    assert validator.validate_zip(bad_cache)[0]
    bad_magic = tmp_path / "notzip.zip"
    bad_magic.write_text("not a zip", encoding="utf-8")
    assert validator.validate_zip(bad_magic)[0]


def test_t44_02_zip_bomb_plausibility(tmp_path):
    zip_path = builder.build_zip(PKG, tmp_path / "pkg.zip")
    errors, _warnings, report = validator.validate_zip(zip_path)
    assert errors == []
    assert report["uncompressed_bytes"] < 256 * 1024 * 1024
    assert report["limits"]["max_compression_ratio"] == validator.MAX_COMPRESSION_RATIO
    assert report["limits"]["max_uncompressed_bytes"] == validator.MAX_UNCOMPRESSED_BYTES

    bomb = _write_zip(
        tmp_path / "bomb.zip",
        {
            "pkg/model.json": "{}",
            "pkg/artifacts/zeros.bin": b"\0" * (2 * 1024 * 1024),
        },
    )
    bomb_errors, _w, bomb_report = validator.validate_zip(bomb)
    assert any("Kompressionsrate" in e for e in bomb_errors)
    assert bomb_report["ratio"] > validator.MAX_COMPRESSION_RATIO


def test_t44_03_manifest_and_hash_verification(tmp_path):
    errors, _warnings, _report = validator.validate_folder(PKG)
    assert errors == []
    zip_path = builder.build_zip(PKG, tmp_path / "pkg.zip")
    errors, _warnings, _report = validator.validate_zip(zip_path)
    assert errors == []

    tampered = tmp_path / "tampered"
    shutil.copytree(PKG, tampered)
    artifact = MANIFEST["artifacts"][0]["path"]
    target = tampered / artifact
    data = bytearray(target.read_bytes())
    data[0] ^= 0xFF
    target.write_bytes(bytes(data))
    tamper_errors, _warnings, _report = validator.validate_folder(tampered)
    assert any(artifact in e and ("sha256" in e or "bytes" in e) for e in tamper_errors)


def test_t44_04_fresh_venv_install_and_smoke(fresh_venv_e2e):
    assert fresh_venv_e2e["ok"] is True
    steps = dict(fresh_venv_e2e["passes"])
    assert "fresh_venv_install" in steps
    assert "smoke_reproduced" in steps
    assert "zip_validate" in steps
    assert "talib." in steps["fresh_venv_install"] or "imports:" in steps["fresh_venv_install"]
    assert not MANIFEST["runtime"].get("system_packages")
    smoke = fresh_venv_e2e["smoke_response"]
    assert validator.validate_response(smoke, MANIFEST, request=SMOKE_REQ) == []
    assert validator.compare_responses(SMOKE_EXPECTED, smoke, MANIFEST) == []


def test_t44_05_second_dataset_with_parameter_overrides(fresh_venv_e2e):
    default = fresh_venv_e2e["second_default"]
    override = fresh_venv_e2e["second_override"]
    request = fresh_venv_e2e["second_request"]
    assert request["symbol"] == "MSFT" and request["timeframe"] == "15m"
    assert request["bars"] != SMOKE_REQ["bars"]
    assert validator.validate_response(default, MANIFEST, request=request) == []
    assert validator.validate_response(override, MANIFEST, request=request) == []
    assert override["meta"]["threshold"] == 0.6
    assert override["meta"]["cooldown_bars"] == 10
    assert override["outputs"] != default["outputs"]
    assert default["meta"]["threshold"] == MANIFEST["evaluation"]["threshold"]
    assert default["meta"]["cooldown_bars"] == MANIFEST["evaluation"]["cooldown_bars"]


def test_t44_06_stateless_determinism_two_runs(tmp_path):
    request = e2e.build_request_from_csv(e2e.RAW_SECOND, bars=180, symbol="MSFT", timeframe="15m")
    proc1, path1, resp1 = _run(sys.executable, request, tmp_path, "run1.json")
    proc2, path2, resp2 = _run(sys.executable, request, tmp_path, "run2.json")
    assert proc1.returncode == 0 and proc2.returncode == 0
    assert resp1 == resp2
    assert path1.read_bytes() == path2.read_bytes()
    assert path1.exists() and path2.exists()


def test_t44_07_response_schema_validation_positive_and_negative(smoke_run):
    assert validator.validate_response(SMOKE_EXPECTED, MANIFEST, request=SMOKE_REQ) == []
    actual = smoke_run["response"]
    assert validator.validate_response(actual, MANIFEST, request=SMOKE_REQ) == []

    broken = copy.deepcopy(actual)
    broken["outputs"]["extra_key"] = [0] * broken["bars"]
    assert any("Keys weichen ab" in e for e in validator.validate_response(broken, MANIFEST))

    broken = copy.deepcopy(actual)
    broken["bars"] = broken["bars"] - 1
    assert any("Länge" in e for e in validator.validate_response(broken, MANIFEST, request=SMOKE_REQ))

    broken = copy.deepcopy(actual)
    broken["outputs"]["prob_high"][WARMUP] = 0.99
    errs = validator.validate_response(broken, MANIFEST, request=SMOKE_REQ)
    assert any("Summe" in e for e in errs)

    broken = copy.deepcopy(actual)
    broken["outputs"]["signal"][0] = 1
    errs = validator.validate_response(broken, MANIFEST, request=SMOKE_REQ)
    assert any("ungültiger Bar muss 0" in e for e in errs)

    broken = copy.deepcopy(actual)
    broken["outputs"]["prob_high"][0] = 0.1
    errs = validator.validate_response(broken, MANIFEST, request=SMOKE_REQ)
    assert any("muss null stehen" in e for e in errs)

    broken = copy.deepcopy(actual)
    broken["outputs"]["signal"][WARMUP] = 2
    errs = validator.validate_response(broken, MANIFEST, request=SMOKE_REQ)
    assert any("nicht in" in e for e in errs)

    out_specs = {o["key"]: o for o in MANIFEST["outputs"]}
    assert out_specs["prob_high"]["pane"] == "separate"
    assert out_specs["signal"]["style"] == "histogram"
    for out in MANIFEST["outputs"]:
        assert out.get("pane", "separate") in ("separate", "overlay")
        assert out.get("style", "line") in ("line", "histogram", "area")


def test_t44_08_side_effects_only_response_and_no_network(tmp_path):
    assert _static_network_imports(PKG / "runtime") == []
    before_pkg = _tree_snapshot(PKG)
    request = copy.deepcopy(SMOKE_REQ)
    req_path = tmp_path / "request.json"
    req_path.write_text(json.dumps(request), encoding="utf-8")
    req_before = _sha256(req_path)
    response_path = tmp_path / "response.json"
    proc = _run_file(sys.executable, req_path, response_path)
    assert proc.returncode == 0, proc.stderr
    assert response_path.is_file()
    assert _tree_snapshot(PKG) == before_pkg
    assert _sha256(req_path) == req_before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["request.json", "response.json"]
    assert not list(PKG.rglob("__pycache__"))
    assert not list(tmp_path.rglob("__pycache__"))
    assert set(_static_network_imports(tmp_path)) == set()
    assert validator.scan_text_for_leaks(
        "token = '1234567890abcdefghijklmnop'", "probe"
    )


def test_t44_09_no_secrets_absolute_paths_in_zip_and_response(smoke_run, tmp_path):
    zip_path = builder.build_zip(PKG, tmp_path / "pkg.zip")
    errors, _warnings, report = validator.validate_zip(zip_path)
    assert errors == []
    assert report["top_folder"] == "turning_point_baseline_opt"
    assert str(ROOT) not in (PKG / "model.json").read_text(encoding="utf-8")
    text_files = [
        p for p in PKG.rglob("*")
        if p.is_file() and p.suffix.lower() in validator.TEXT_SUFFIXES
    ]
    for path in text_files:
        text = path.read_text(encoding="utf-8")
        assert str(ROOT) not in text
        assert "/content/" not in text
        assert "/tmp/" not in text
        assert validator.scan_text_for_leaks(text, path.name) == []
    response_text = json.dumps(smoke_run["response"], ensure_ascii=False)
    assert "/content/" not in response_text
    assert "/tmp/" not in response_text
    assert "/root/" not in response_text
    assert validator.scan_text_for_leaks(response_text, "response") == []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            assert validator.safe_rel_path(info.filename)
            assert not info.filename.startswith("/")
            assert ".." not in Path(info.filename).parts


def test_t44_10_warmup_semantics_installed_package(fresh_venv_e2e):
    response = fresh_venv_e2e["smoke_response"]
    outputs = response["outputs"]
    assert len(outputs["valid_features"]) == len(SMOKE_REQ["bars"])
    for i in range(WARMUP):
        assert outputs["valid_features"][i] is False
        assert outputs["prob_high"][i] is None
        assert outputs["prob_neutral"][i] is None
        assert outputs["prob_low"][i] is None
        assert outputs["confidence"][i] is None
        assert outputs["signal"][i] == 0
        assert outputs["raw_signal"][i] == 0
    assert outputs["valid_features"][WARMUP] is True
    assert outputs["prob_high"][WARMUP] is not None
    assert outputs["signal"][WARMUP] in (-1, 0, 1)


def test_t44_11_too_few_bars_installed_semantics(tmp_path):
    request = copy.deepcopy(SMOKE_REQ)
    request["bars"] = request["bars"][: MIN_BARS - 1]
    req_path = tmp_path / "short_request.json"
    req_path.write_text(json.dumps(request), encoding="utf-8")
    response_path = tmp_path / "short_response.json"
    response_path.write_text("SENTINEL", encoding="utf-8")
    proc = _run_file(sys.executable, req_path, response_path)
    assert proc.returncode != 0
    assert proc.stderr.strip()
    assert response_path.read_text(encoding="utf-8") == "SENTINEL"
    missing_path = tmp_path / "missing_response.json"
    proc2 = _run_file(sys.executable, req_path, missing_path)
    assert proc2.returncode != 0
    assert not missing_path.exists()


def test_t44_12_request_without_vw_close_fallback(smoke_run, tmp_path):
    request = copy.deepcopy(SMOKE_REQ)
    for bar in request["bars"]:
        bar.pop("vw", None)
    proc, _path, response = _run(sys.executable, request, tmp_path, "novw.json")
    assert proc.returncode == 0, proc.stderr
    assert response["meta"]["vw_source"] == "close_fallback"
    assert any("Close" in w for w in response["warnings"])
    assert validator.validate_response(response, MANIFEST, request=request) == []
    assert response["outputs"]["valid_features"] == smoke_run["response"]["outputs"]["valid_features"]
    assert response["outputs"]["signal"] != [] and len(response["outputs"]["signal"]) == response["bars"]
