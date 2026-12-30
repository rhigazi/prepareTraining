"""T46.09-T46.11, T46.14: RHCharting-Paket rsi_divergence_opt v2.0.0 (A46)."""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import build_rsi_divergence_package_v2 as pkg_builder  # noqa: E402
import validate_rhcharting_package as validator  # noqa: E402
import verify_rhcharting_e2e as e2e  # noqa: E402

PACKAGE_DIR = pkg_builder.PACKAGE_DIR
ZIP_PATH = REPO / "rhcharting_package" / "rsi_divergence_opt_v2.zip"

REQUIRED_PARAMS = (
    "threshold", "cooldown_bars", "rsi_period", "lookback", "min_gap", "mode",
    "tolerance", "price_tolerance_atr", "atr_period", "sma_fast", "sma_slow",
)


@pytest.fixture(scope="module")
def built_v2():
    manifest, smoke = pkg_builder.build_package(PACKAGE_DIR)
    zip_path = pkg_builder.build_zip(PACKAGE_DIR, ZIP_PATH)
    return manifest, smoke, zip_path


def _run_adapter(package_dir: Path, request_path: Path, response_path: Path):
    return subprocess.run(
        [sys.executable, "runtime/adapter.py",
         "--request", str(request_path), "--response", str(response_path)],
        cwd=package_dir, capture_output=True, text=True, timeout=180,
    )


def _load_smoke():
    return json.loads((PACKAGE_DIR / "reference" / "smoke_request.json")
                      .read_text(encoding="utf-8"))


def _write_req(tmp_path: Path, name: str, req: dict) -> Path:
    path = tmp_path / f"{name}.json"
    path.write_text(json.dumps(req), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# T46.09 Manifest
# ---------------------------------------------------------------------------
def test_t46_09_manifest_deklariert_alle_parameter_und_validator_gruen(built_v2):
    manifest, smoke, zip_path = built_v2
    assert manifest["schema"] == "rhcharting.model"
    assert manifest["schema_version"] == 1
    assert manifest["task"] == "turning_point"
    assert manifest["id"] == "rsi_divergence_opt"
    assert manifest["version"] == "2.0.0"
    assert manifest["runtime"]["requirements"] == "runtime/requirements.txt"
    params = manifest["evaluation"]["parameters"]
    for key in REQUIRED_PARAMS:
        assert key in params, f"Parameter fehlt im Manifest: {key}"
        spec = params[key]
        assert "type" in spec and "default" in spec, key
        if spec["type"] in ("integer", "number"):
            assert "min" in spec and "max" in spec, key
            assert spec["min"] <= spec["default"] <= spec["max"], key
        elif spec["type"] == "enum":
            assert spec["default"] in spec["values"]
    assert params["lookback"]["min"] == 10
    assert params["lookback"]["max"] == 100
    assert params["sma_fast"]["default"] == 38
    assert params["sma_slow"]["default"] == 80
    assert params["mode"]["values"] == ["regular", "hidden", "both"]
    config = json.loads((PACKAGE_DIR / "artifacts" / "model_config.json")
                        .read_text(encoding="utf-8"))
    assert config["package_version"] == "2.0.0"
    assert config["data"]["feature_count"] == 15
    assert "default_params" in config
    errors, _warnings, _ = validator.validate_folder(PACKAGE_DIR)
    assert not errors, errors
    errors, warnings, report = validator.validate_zip(zip_path)
    assert not errors, errors
    assert report["manifest_version"] == "2.0.0"
    assert not any("system_packages" in w for w in warnings)
    assert smoke["bars"] == 300
    assert smoke["outputs"]["valid_features"][0] is False
    assert smoke["outputs"]["prob_high"][0] is None


def test_t46_09_param_ranges_manifest_gleich_code(built_v2):
    from rsi_divergence import DivergenceConfigError, validate_a46_params
    manifest, _, _ = built_v2
    params = manifest["evaluation"]["parameters"]
    base = {
        "rsi_period": 14, "lookback": 20, "min_gap": 5, "mode": "regular",
        "tolerance": 2.0, "price_tolerance_atr": 0.0, "atr_period": 14,
        "sma_fast": 38, "sma_slow": 80,
    }
    for key, spec in params.items():
        if key in ("threshold", "cooldown_bars"):
            continue  # Evaluation-Parameter des Adapters, nicht DivergenceConfig
        assert key in base
        default = spec.get("default")
        validate_a46_params({**base, key: default})
        if spec["type"] in ("integer", "number"):
            for bad in (spec["min"] - 1, spec["max"] + 1):
                with pytest.raises(DivergenceConfigError):
                    validate_a46_params({**base, key: bad})
        elif spec["type"] == "enum":
            with pytest.raises(DivergenceConfigError):
                validate_a46_params({**base, key: "ungueltig"})


def test_t46_09_a45_paket_bleibt_v1(built_v2):
    a45_manifest = json.loads(
        (REPO / "rhcharting_package" / "rsi_divergence_opt" / "model.json")
        .read_text(encoding="utf-8"))
    assert a45_manifest["version"] == "1.0.0"
    assert "lookback" not in a45_manifest["evaluation"]["parameters"]


# ---------------------------------------------------------------------------
# T46.10 Adapter-Parameter
# ---------------------------------------------------------------------------
def test_t46_10_smoke_deterministisch_und_threshold_override(built_v2, tmp_path):
    manifest, _smoke_expected, _ = built_v2
    req_path = PACKAGE_DIR / "reference" / "smoke_request.json"
    out1 = tmp_path / "r1.json"
    out2 = tmp_path / "r2.json"
    p1 = _run_adapter(PACKAGE_DIR, req_path, out1)
    p2 = _run_adapter(PACKAGE_DIR, req_path, out2)
    assert p1.returncode == 0, p1.stderr
    assert p2.returncode == 0, p2.stderr
    assert out1.read_text(encoding="utf-8") == out2.read_text(encoding="utf-8")
    actual = json.loads(out1.read_text(encoding="utf-8"))
    expected_saved = json.loads(
        (PACKAGE_DIR / "reference" / "smoke_expected.json").read_text(encoding="utf-8"))
    assert actual == expected_saved
    req = _load_smoke()
    assert validator.validate_response(actual, manifest, request=req) == []
    assert validator.compare_responses(expected_saved, actual, manifest) == []
    override = copy.deepcopy(req)
    override["params"] = {"threshold": 0.6, "cooldown_bars": 10}
    ov_path = _write_req(tmp_path, "override", override)
    ov_out = tmp_path / "override_resp.json"
    p3 = _run_adapter(PACKAGE_DIR, ov_path, ov_out)
    assert p3.returncode == 0, p3.stderr
    resp = json.loads(ov_out.read_text(encoding="utf-8"))
    assert validator.validate_response(resp, manifest, request=override) == []
    assert resp["meta"]["threshold"] == 0.6
    assert resp["meta"]["cooldown_bars"] == 10
    assert resp["outputs"] != actual["outputs"]


def test_t46_10_alle_divergenz_parameter_wirken_im_adapter(built_v2, tmp_path):
    manifest, _, _ = built_v2
    req = _load_smoke()
    variants = {
        "a": {"lookback": 10, "rsi_period": 14},
        "b": {"lookback": 100, "rsi_period": 21},
        "c": {"sma_fast": 20, "sma_slow": 50},
        "d": {"mode": "both", "tolerance": 0.5, "min_gap": 10,
              "price_tolerance_atr": 0.2, "atr_period": 21},
    }
    responses = {}
    for name, params in variants.items():
        r = copy.deepcopy(req)
        r["params"] = params
        rp = _write_req(tmp_path, f"var_{name}", r)
        op = tmp_path / f"var_{name}_out.json"
        proc = _run_adapter(PACKAGE_DIR, rp, op)
        assert proc.returncode == 0, proc.stderr
        resp = json.loads(op.read_text(encoding="utf-8"))
        assert validator.validate_response(resp, manifest, request=r) == []
        for key, value in params.items():
            assert resp["meta"]["params"][key] == value
        responses[name] = resp
    # lookback/rsi unterscheiden sich nachweisbar in den Signalen.
    assert responses["a"]["outputs"]["signal"] != responses["b"]["outputs"]["signal"]
    assert responses["a"]["outputs"] != responses["b"]["outputs"]
    # SMA-Override aendert Features/Outputs gegenueber Default.
    assert responses["c"]["outputs"] != responses["d"]["outputs"]
    assert "sma_fast" in responses["c"]["meta"]["params"]


def test_t46_10_ungueltige_parameter_klarer_fehler_ohne_halbe_response(built_v2, tmp_path):
    req = _load_smoke()
    bad_cases = [
        {"lookback": 9}, {"lookback": 101}, {"lookback": 10.5},
        {"rsi_period": 1}, {"rsi_period": 201}, {"rsi_period": "14"},
        {"sma_fast": 80, "sma_slow": 80}, {"sma_fast": 100, "sma_slow": 50},
        {"mode": "unbekannt"}, {"tolerance": -1}, {"tolerance": True},
        {"min_gap": 0}, {"atr_period": 1}, {"price_tolerance_atr": -0.1},
        {"threshold": 1.5}, {"cooldown_bars": 0},
    ]
    for i, patch in enumerate(bad_cases):
        r = copy.deepcopy(req)
        r["params"] = patch
        rp = _write_req(tmp_path, f"bad_{i}", r)
        op = tmp_path / f"bad_{i}_out.json"
        proc = _run_adapter(PACKAGE_DIR, rp, op)
        assert proc.returncode != 0, f"{patch} haette abgelehnt werden muessen"
        assert "Adapter-Fehler" in proc.stderr
        assert not op.exists(), "keine halbe Response bei Fehler"


def test_t46_10_unbekannter_parameter_dokumentiert_ignoriert(built_v2, tmp_path):
    manifest, _, _ = built_v2
    req = _load_smoke()
    r = copy.deepcopy(req)
    r["params"] = {"unbekannt_xyz": 1}
    rp = _write_req(tmp_path, "unknown", r)
    op = tmp_path / "unknown_out.json"
    proc = _run_adapter(PACKAGE_DIR, rp, op)
    assert proc.returncode == 0, proc.stderr
    resp = json.loads(op.read_text(encoding="utf-8"))
    assert validator.validate_response(resp, manifest, request=r) == []
    assert any("Unbekannter Parameter ignoriert: unbekannt_xyz" in w
               for w in resp["warnings"])


# ---------------------------------------------------------------------------
# T46.14 SMA-Cross-Features kausal + variierbar
# ---------------------------------------------------------------------------
def test_t46_14_sma_cross_features_kausal_und_periodenabhaengig():
    spec = importlib.util.spec_from_file_location(
        "a46_pkg_features",
        PACKAGE_DIR / "runtime" / "lib" / "features.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    n = 300
    idx = np.arange(n)
    close = (100 + 5 * np.sin(2 * np.pi * idx / 60)
             + np.cumsum(np.random.default_rng(3).normal(0, 0.05, n))).tolist()
    atr = [1.0] * n
    f_38_80 = mod.sma_cross_features(close, atr, 38, 80)
    f_20_50 = mod.sma_cross_features(close, atr, 20, 50)
    assert f_38_80["bars_since"][-1] != f_20_50["bars_since"][-1] or \
        f_38_80["spread"][-1] != pytest.approx(f_20_50["spread"][-1])
    cut = 180
    close2 = list(close)
    for i in range(cut + 1, n):
        close2[i] = 40.0
    changed = mod.sma_cross_features(close2, atr, 38, 80)
    for t in range(cut + 1):
        assert changed["bars_since"][t] == f_38_80["bars_since"][t]
        assert changed["last_dir"][t] == f_38_80["last_dir"][t]
        assert changed["cross"][t] == f_38_80["cross"][t]
        if f_38_80["spread"][t] == f_38_80["spread"][t]:  # not NaN
            assert changed["spread"][t] == pytest.approx(f_38_80["spread"][t])


def test_t46_14_adapter_sma_override_aendert_signale_und_ungueltig_lehnt_ab(built_v2, tmp_path):
    manifest, _, _ = built_v2
    req = _load_smoke()
    # laengeres Fenster fuer aussagekraeftige Signale
    r = copy.deepcopy(req)
    r["params"] = {"sma_fast": 38, "sma_slow": 80}
    rp = _write_req(tmp_path, "sma_default", r)
    op = tmp_path / "sma_default_out.json"
    p = _run_adapter(PACKAGE_DIR, rp, op)
    assert p.returncode == 0, p.stderr
    r2 = copy.deepcopy(req)
    r2["params"] = {"sma_fast": 10, "sma_slow": 30}
    rp2 = _write_req(tmp_path, "sma_alt", r2)
    op2 = tmp_path / "sma_alt_out.json"
    p2 = _run_adapter(PACKAGE_DIR, rp2, op2)
    assert p2.returncode == 0, p2.stderr
    resp1 = json.loads(op.read_text(encoding="utf-8"))
    resp2 = json.loads(op2.read_text(encoding="utf-8"))
    assert validator.validate_response(resp1, manifest, request=r) == []
    assert validator.validate_response(resp2, manifest, request=r2) == []
    assert resp1["outputs"] != resp2["outputs"]
    # ungueltig fast>=slow -> klarer Fehler
    bad = copy.deepcopy(req)
    bad["params"] = {"sma_fast": 60, "sma_slow": 60}
    bp = _write_req(tmp_path, "sma_bad", bad)
    bo = tmp_path / "sma_bad_out.json"
    pb = _run_adapter(PACKAGE_DIR, bp, bo)
    assert pb.returncode != 0
    assert "sma_fast" in pb.stderr
    assert not bo.exists()


# ---------------------------------------------------------------------------
# T46.11 E2E mit Overrides (frisches venv, Paketbaum unveraendert)
# ---------------------------------------------------------------------------
def test_t46_11_frisches_venv_e2e_mit_parameter_overrides(built_v2):
    result = e2e.run_e2e(zip_path=ZIP_PATH, keep=False, model="rsi_divergence_v2")
    assert result["ok"] is True
    steps = {name for name, _detail in result["passes"]}
    for needed in ("zip_validate", "fresh_venv_install", "smoke_reproduced",
                   "determinism", "second_dataset_override",
                   "divergence_param_overrides", "no_package_writes"):
        assert needed in steps, f"E2E-Schritt fehlt: {needed}"


def test_t46_11_keine_pycache_oder_absoluten_pfade_im_paket(built_v2, tmp_path):
    manifest, smoke, _ = built_v2
    snapshot_before = {p.relative_to(PACKAGE_DIR).as_posix(): p.stat().st_size
                       for p in PACKAGE_DIR.rglob("*") if p.is_file()}
    req_path = PACKAGE_DIR / "reference" / "smoke_request.json"
    out = tmp_path / "side.json"
    proc = _run_adapter(PACKAGE_DIR, req_path, out)
    assert proc.returncode == 0, proc.stderr
    snapshot_after = {p.relative_to(PACKAGE_DIR).as_posix(): p.stat().st_size
                      for p in PACKAGE_DIR.rglob("*") if p.is_file()}
    assert snapshot_before == snapshot_after
    assert not any("__pycache__" in k or k.endswith(".pyc") for k in snapshot_after)
    text = json.dumps(smoke, ensure_ascii=False)
    assert "/content/" not in text and "/tmp/" not in text
    assert "token" not in text.lower()
    for path in PACKAGE_DIR.rglob("*"):
        if path.is_file() and path.suffix in (".py", ".md", ".txt", ".json"):
            content = path.read_text(encoding="utf-8", errors="ignore")
            assert "/content/" not in content, f"absoluter Pfad in {path}"
            assert validator.scan_text_for_leaks(content, str(path)) == []
    errors, _warnings, _report = validator.validate_folder(PACKAGE_DIR)
    assert not errors
