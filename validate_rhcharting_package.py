#!/usr/bin/env python3
"""Standalone validator for RHCharting Model Package v1 (folder or ZIP).

Checks the creator-side obligations of docs/rhcharting-model-package-v1.md
sections 1-11:
  * ZIP upload safety: one model.json at root or one top-level folder, relative
    paths only, no symlinks, no __pycache__/.pyc/.venv, size and ZIP-bomb limits
  * manifest fields, paths, artifact sizes and SHA-256 hashes
  * smoke verification references
  * output/rendering metadata (key/kind/semantic/range/values/nullable/pane/style)
  * absence of secrets and absolute paths in package text files
  * response JSON schema validation and smoke tolerance comparison

Usage:
    python3 validate_rhcharting_package.py rhcharting_package/turning_point_baseline_opt.zip
    python3 validate_rhcharting_package.py rhcharting_package/turning_point_baseline_opt
    python3 validate_rhcharting_package.py <zip> --json

ZIP-bomb limits (documented & enforced):
    compressed ZIP <= 256 MiB, unpacked total <= 256 MiB, <= 2000 entries,
    per-entry and total compression ratio <= 100:1.
"""

import argparse
import hashlib
import json
import math
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath

MAX_ZIP_BYTES = 256 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 256 * 1024 * 1024
MAX_ENTRIES = 2000
MAX_COMPRESSION_RATIO = 100.0

FORBIDDEN_PARTS = {"__pycache__", ".venv", ".git", ".pytest_cache"}
FORBIDDEN_SUFFIXES = {".pyc", ".pyo"}
TEXT_SUFFIXES = {".json", ".py", ".txt", ".md", ".yaml", ".yml", ".toml", ".cfg"}
ID_RE = re.compile(r"^[a-z][a-z0-9_-]{2,63}$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DRIVE_RE = re.compile(r"^[A-Za-z]:")

SECRET_PATTERNS = [
    ("telegram-token-like", re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{30,}\b")),
    (
        "secret-assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|secret|password|passwd|token)\b"
            r"\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{12,}"
        ),
    ),
]
ABS_PATH_RE = re.compile(
    r"(^|[\s\"'`(=:,\[])/(?:content|tmp|root|home|usr|etc|var|opt|workspace|mnt|Users)/"
)
WINDOWS_PATH_RE = re.compile(r"\b[A-Za-z]:\\\\")


def _strip_code_block_lines(text):
    return text


def scan_text_for_leaks(text, label):
    errors = []
    for name, pattern in SECRET_PATTERNS:
        match = pattern.search(text)
        if match:
            errors.append(f"{label}: mögliche Secrets gefunden ({name})")
    if ABS_PATH_RE.search(text):
        errors.append(f"{label}: absoluter Pfad gefunden")
    if WINDOWS_PATH_RE.search(text):
        errors.append(f"{label}: Windows-Pfad gefunden")
    return errors


def safe_rel_path(path):
    if not isinstance(path, str) or not path:
        return False
    if path.startswith("/") or path.startswith("\\") or "\\" in path:
        return False
    if DRIVE_RE.match(path):
        return False
    pure = PurePosixPath(path)
    if pure.is_absolute():
        return False
    for part in pure.parts:
        if part in ("", ".", ".."):
            return False
    return True


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _finite_number(value):
    return _is_number(value) and math.isfinite(float(value))


def validate_manifest(manifest, read_bytes, rel_files, package_label="package"):
    """Validate manifest + artifacts against the actual package files."""
    errors = []
    warnings = []
    rel_set = set(rel_files)

    if not isinstance(manifest, dict):
        return [f"{package_label}: model.json ist kein JSON-Objekt"], warnings

    def need(field, expected_type, label=None):
        key = label or field
        if field not in manifest:
            errors.append(f"{package_label}: Pflichtfeld '{key}' fehlt in model.json")
            return None
        value = manifest[field]
        if expected_type is int:
            if not isinstance(value, int) or isinstance(value, bool):
                errors.append(f"{package_label}: '{key}' muss int sein")
                return None
        elif expected_type is str:
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{package_label}: '{key}' muss ein nichtleerer String sein")
                return None
        elif expected_type is list:
            if not isinstance(value, list):
                errors.append(f"{package_label}: '{key}' muss eine Liste sein")
                return None
        elif expected_type is dict:
            if not isinstance(value, dict):
                errors.append(f"{package_label}: '{key}' muss ein Objekt sein")
                return None
        return value

    if need("schema", str) != "rhcharting.model":
        errors.append(f"{package_label}: schema muss 'rhcharting.model' sein")
    if need("schema_version", int) != 1:
        errors.append(f"{package_label}: schema_version muss 1 sein")
    model_id = need("id", str)
    if model_id and not ID_RE.match(model_id):
        errors.append(f"{package_label}: id verletzt Muster ^[a-z][a-z0-9_-]{{2,63}}$")
    need("name", str)
    version = need("version", str)
    if version and not SEMVER_RE.match(version):
        errors.append(f"{package_label}: version ist kein SemVer: {version!r}")
    if need("task", str) != "turning_point":
        errors.append(f"{package_label}: task muss 'turning_point' sein")

    runtime = need("runtime", dict) or {}
    if runtime.get("kind") != "python":
        errors.append(f"{package_label}: runtime.kind muss 'python' sein")
    if not isinstance(runtime.get("python"), str) or not runtime.get("python"):
        errors.append(f"{package_label}: runtime.python fehlt")
    for field in ("requirements", "entrypoint"):
        rel = runtime.get(field)
        if not safe_rel_path(rel):
            errors.append(f"{package_label}: runtime.{field} ist kein sicherer relativer Pfad")
        elif rel not in rel_set:
            errors.append(f"{package_label}: runtime.{field} verweist auf fehlende Datei {rel}")
    if runtime.get("system_packages"):
        warnings.append(
            f"{package_label}: runtime.system_packages gesetzt (A44 erwartet reine pip-Lösung)"
        )

    inputs = need("inputs", dict) or {}
    columns = inputs.get("columns", [])
    if not isinstance(columns, list) or not {"t", "o", "h", "l", "c", "v"}.issubset(set(columns)):
        errors.append(f"{package_label}: inputs.columns muss t,o,h,l,c,v enthalten")
    if "vw" not in (inputs.get("optional_columns") or []):
        errors.append(f"{package_label}: inputs.optional_columns muss vw enthalten")
    if not isinstance(inputs.get("warmup_bars"), int) or isinstance(inputs.get("warmup_bars"), bool):
        errors.append(f"{package_label}: inputs.warmup_bars muss int sein")
    if not isinstance(inputs.get("min_bars"), int) or isinstance(inputs.get("min_bars"), bool):
        errors.append(f"{package_label}: inputs.min_bars muss int sein")
    if not isinstance(inputs.get("timeframes"), list) or not inputs.get("timeframes"):
        errors.append(f"{package_label}: inputs.timeframes fehlt oder ist leer")

    outputs = need("outputs", list) or []
    declared_keys = []
    outputs_by_key = {}
    valid_kinds = {"probability", "signal", "value", "boolean"}
    valid_panes = {"separate", "overlay"}
    valid_styles = {"line", "histogram", "area"}
    for idx, out in enumerate(outputs):
        if not isinstance(out, dict):
            errors.append(f"{package_label}: outputs[{idx}] ist kein Objekt")
            continue
        key = out.get("key")
        if not isinstance(key, str) or not key:
            errors.append(f"{package_label}: outputs[{idx}].key fehlt")
            continue
        if key in declared_keys:
            errors.append(f"{package_label}: doppelter output-key {key}")
        declared_keys.append(key)
        outputs_by_key[key] = out
        for req in ("label", "kind"):
            if not isinstance(out.get(req), str) or not out.get(req):
                errors.append(f"{package_label}: output {key}: '{req}' fehlt")
        kind = out.get("kind")
        if kind not in valid_kinds:
            errors.append(f"{package_label}: output {key}: unbekannter kind {kind!r}")
        pane = out.get("pane", "separate")
        if pane not in valid_panes:
            errors.append(f"{package_label}: output {key}: pane muss in {sorted(valid_panes)} sein")
        style = out.get("style", "line")
        if style not in valid_styles:
            errors.append(f"{package_label}: output {key}: style muss in {sorted(valid_styles)} sein")
        if not isinstance(out.get("nullable", False), bool):
            errors.append(f"{package_label}: output {key}: nullable muss bool sein")

    expected_keys = {
        "prob_high", "prob_neutral", "prob_low", "signal", "raw_signal",
        "confidence", "valid_features",
    }
    if not expected_keys.issubset(set(declared_keys)):
        errors.append(
            f"{package_label}: turning_point outputs fehlen: {sorted(expected_keys - set(declared_keys))}"
        )
    for key, semantic in (
        ("prob_high", "high_probability"),
        ("prob_neutral", "neutral_probability"),
        ("prob_low", "low_probability"),
    ):
        out = outputs_by_key.get(key)
        if out:
            if out.get("kind") != "probability" or out.get("semantic") != semantic:
                errors.append(f"{package_label}: {key} muss probability/{semantic} sein")
            if out.get("range") != [0, 1] or out.get("nullable") is not True:
                errors.append(f"{package_label}: {key} braucht range [0,1] und nullable true")
            if out.get("pane", "separate") != "separate":
                errors.append(f"{package_label}: {key} muss pane 'separate' haben")
            if out.get("style", "line") != "line":
                errors.append(f"{package_label}: {key} muss style 'line' haben")
    for key, semantic in (("signal", "signal"), ("raw_signal", "raw_signal")):
        out = outputs_by_key.get(key)
        if out:
            if out.get("kind") != "signal" or out.get("semantic") != semantic:
                errors.append(f"{package_label}: {key} muss signal/{semantic} sein")
            if out.get("values") != [-1, 0, 1] or out.get("nullable") is not False:
                errors.append(f"{package_label}: {key} braucht values [-1,0,1] und nullable false")
            if out.get("pane", "separate") != "separate" or out.get("style", "line") != "histogram":
                errors.append(f"{package_label}: {key} braucht pane separate / style histogram")
    out = outputs_by_key.get("confidence")
    if out:
        if out.get("kind") != "value" or out.get("semantic") != "confidence":
            errors.append(f"{package_label}: confidence muss value/confidence sein")
        if out.get("range") != [0, 1] or out.get("nullable") is not True:
            errors.append(f"{package_label}: confidence braucht range [0,1] und nullable true")
    out = outputs_by_key.get("valid_features")
    if out:
        if out.get("kind") != "boolean" or out.get("semantic") != "valid":
            errors.append(f"{package_label}: valid_features muss boolean/valid sein")
        if out.get("nullable") is not False:
            errors.append(f"{package_label}: valid_features braucht nullable false")

    evaluation = need("evaluation", dict) or {}
    if evaluation.get("type") != "turning_point":
        errors.append(f"{package_label}: evaluation.type muss 'turning_point' sein")
    label_rule = evaluation.get("label_rule") or {}
    expected_rule = {
        "type": "swing_high_low",
        "window_left": 6,
        "window_right": 6,
        "min_move_atr": 1.5,
        "atr_period": 14,
        "future_horizon_bars": 6,
    }
    for key, value in expected_rule.items():
        if label_rule.get(key) != value:
            errors.append(f"{package_label}: evaluation.label_rule.{key} muss {value!r} sein")
    if "conflict_resolution" not in label_rule:
        errors.append(f"{package_label}: evaluation.label_rule.conflict_resolution fehlt")
    if evaluation.get("threshold") != 0.5 or evaluation.get("cooldown_bars") != 5:
        errors.append(f"{package_label}: evaluation Defaults müssen threshold 0.5 / cooldown 5 sein")
    params = evaluation.get("parameters") or {}
    for key in ("threshold", "cooldown_bars"):
        if key not in params:
            errors.append(f"{package_label}: evaluation.parameters.{key} fehlt")

    training = need("training", dict) or {}
    if not isinstance(training.get("symbols"), list) or not training.get("symbols"):
        errors.append(f"{package_label}: training.symbols fehlt")
    if training.get("timeframes") != inputs.get("timeframes"):
        errors.append(f"{package_label}: training.timeframes passt nicht zu inputs.timeframes")
    if not isinstance(training.get("rows"), int) or training.get("rows", 0) <= 0:
        errors.append(f"{package_label}: training.rows ungültig")
    splits = training.get("splits") or {}
    for split in ("train", "val", "test", "oot"):
        if split not in splits:
            errors.append(f"{package_label}: training.splits.{split} fehlt")
        elif not isinstance(splits[split], dict) or "start" not in splits[split] or "end" not in splits[split]:
            errors.append(f"{package_label}: training.splits.{split} braucht start/end")

    ref = need("reference_metrics", dict) or {}
    for key in ("val_f1", "test_f1", "oot_f1"):
        if not _finite_number(ref.get(key)):
            errors.append(f"{package_label}: reference_metrics.{key} fehlt")
    if ref.get("threshold") != 0.5 or ref.get("cooldown_bars") != 5:
        errors.append(f"{package_label}: reference_metrics threshold/cooldown muss 0.5/5 sein")

    verification = need("verification", dict) or {}
    for field in ("smoke_request", "smoke_expected"):
        rel = verification.get(field)
        if not safe_rel_path(rel):
            errors.append(f"{package_label}: verification.{field} ist kein sicherer relativer Pfad")
        elif rel not in rel_set:
            errors.append(f"{package_label}: verification.{field} verweist auf fehlende Datei {rel}")
    tolerance = verification.get("tolerance") or {}
    for key in ("probability_abs", "value_abs", "signal_exact"):
        if key not in tolerance:
            errors.append(f"{package_label}: verification.tolerance.{key} fehlt")

    artifacts = need("artifacts", list) or []
    seen_artifact_paths = set()
    artifact_roles = set()
    for idx, artifact in enumerate(artifacts):
        if not isinstance(artifact, dict):
            errors.append(f"{package_label}: artifacts[{idx}] ist kein Objekt")
            continue
        rel = artifact.get("path")
        role = artifact.get("role")
        if role:
            artifact_roles.add(role)
        if not safe_rel_path(rel):
            errors.append(f"{package_label}: artifacts[{idx}].path unsicher: {rel!r}")
            continue
        if rel in seen_artifact_paths:
            errors.append(f"{package_label}: doppelter artifacts-Pfad: {rel}")
        seen_artifact_paths.add(rel)
        if rel not in rel_set:
            errors.append(f"{package_label}: artifacts-Pfad fehlt im Paket: {rel}")
            continue
        if not isinstance(artifact.get("sha256"), str) or not SHA256_RE.match(artifact["sha256"]):
            errors.append(f"{package_label}: artifact {rel}: sha256 ungültig")
        if not isinstance(artifact.get("bytes"), int) or isinstance(artifact.get("bytes"), bool):
            errors.append(f"{package_label}: artifact {rel}: bytes muss int sein")
        payload = read_bytes(rel)
        if payload is None:
            errors.append(f"{package_label}: artifact {rel} nicht lesbar")
            continue
        if len(payload) != artifact.get("bytes"):
            errors.append(
                f"{package_label}: artifact {rel}: bytes {artifact.get('bytes')} != {len(payload)}"
            )
        digest = hashlib.sha256(payload).hexdigest()
        if digest != artifact.get("sha256"):
            errors.append(f"{package_label}: artifact {rel}: sha256 stimmt nicht")
    if "scaler" not in artifact_roles:
        errors.append(f"{package_label}: kein artifact mit Rolle 'scaler'")
    if "config" not in artifact_roles:
        errors.append(f"{package_label}: kein artifact mit Rolle 'config'")
    if not ({"model", "checkpoint", "weights"} & artifact_roles):
        errors.append(f"{package_label}: kein Modell-Artefakt (model/checkpoint/weights)")

    return errors, warnings


def _scan_package_texts(rel_files, read_bytes, package_label):
    errors = []
    for rel in sorted(rel_files):
        path = PurePosixPath(rel)
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name != "model.json":
            continue
        payload = read_bytes(rel)
        if payload is None:
            continue
        try:
            text = payload.decode("utf-8")
        except UnicodeDecodeError:
            continue
        errors.extend(scan_text_for_leaks(text, f"{package_label}/{rel}"))
    return errors


def validate_folder(folder):
    folder = Path(folder)
    errors = []
    warnings = []
    report = {"source": str(folder), "kind": "folder"}
    if not folder.is_dir():
        return [f"Ordner nicht gefunden: {folder}"], warnings, report
    model_files = [p for p in folder.rglob("model.json")]
    if len(model_files) != 1 or model_files[0].parent != folder:
        errors.append(
            f"Ordner muss genau eine model.json an der Wurzel enthalten (gefunden: {len(model_files)})"
        )
    rel_files = []
    symlinks = []
    total_bytes = 0
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if p.is_symlink():
            symlinks.append(rel)
        if not p.is_file():
            continue
        rel_files.append(rel)
        total_bytes += p.stat().st_size
        parts = PurePosixPath(rel).parts
        if any(part in FORBIDDEN_PARTS for part in parts):
            errors.append(f"verbotene Datei/Ordner im Paket: {rel}")
        if p.suffix.lower() in FORBIDDEN_SUFFIXES:
            errors.append(f"verbotene Datei-Endung im Paket: {rel}")
        if not safe_rel_path(rel):
            errors.append(f"unsicherer Pfad im Paket: {rel}")
    for rel in symlinks:
        errors.append(f"Symlink im Paket nicht erlaubt: {rel}")
    report.update({
        "files": len(rel_files),
        "uncompressed_bytes": total_bytes,
        "ratio": 1.0,
        "limits": {
            "max_zip_bytes": MAX_ZIP_BYTES,
            "max_uncompressed_bytes": MAX_UNCOMPRESSED_BYTES,
            "max_entries": MAX_ENTRIES,
            "max_compression_ratio": MAX_COMPRESSION_RATIO,
        },
    })
    if total_bytes > MAX_UNCOMPRESSED_BYTES:
        errors.append("Paket überschreitet das Größenlimit")
    if "model.json" not in rel_files:
        return errors, warnings, report

    def read_bytes(rel):
        path = folder / rel
        return path.read_bytes() if path.is_file() else None

    try:
        manifest = json.loads(read_bytes("model.json").decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"model.json nicht lesbar: {exc}")
        return errors, warnings, report
    man_errors, man_warnings = validate_manifest(manifest, read_bytes, rel_files, folder.name)
    errors.extend(man_errors)
    warnings.extend(man_warnings)
    errors.extend(_scan_package_texts(rel_files, read_bytes, folder.name))
    report["manifest_id"] = manifest.get("id")
    report["manifest_version"] = manifest.get("version")
    return errors, warnings, report


def validate_zip(zip_path):
    zip_path = Path(zip_path)
    errors = []
    warnings = []
    report = {"source": str(zip_path), "kind": "zip"}
    if not zip_path.is_file():
        return [f"ZIP nicht gefunden: {zip_path}"], warnings, report
    zip_bytes = zip_path.stat().st_size
    report["zip_bytes"] = zip_bytes
    if zip_bytes > MAX_ZIP_BYTES:
        errors.append(f"ZIP zu groß: {zip_bytes} Bytes > {MAX_ZIP_BYTES}")
    if not zipfile.is_zipfile(zip_path):
        return errors + ["Datei ist kein gültiges ZIP"], warnings, report
    if zip_path.read_bytes()[:4] != b"PK\x03\x04":
        errors.append("ZIP-Magic-Bytes fehlen (kein rohes ZIP)")

    with zipfile.ZipFile(zip_path) as zf:
        infos = zf.infolist()
        entries = [i for i in infos if not i.is_dir()]
        if len(entries) > MAX_ENTRIES:
            errors.append(f"ZIP hat zu viele Einträge: {len(entries)} > {MAX_ENTRIES}")
        total_uncompressed = 0
        total_compressed = 0
        names = {}
        for info in entries:
            name = info.filename
            if not safe_rel_path(name):
                errors.append(f"ZIP: unsicherer/absoluter Pfad: {name!r}")
            if info.flag_bits & 0x1:
                errors.append(f"ZIP: verschlüsselter Eintrag nicht erlaubt: {name}")
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                errors.append(f"ZIP: Symlink nicht erlaubt: {name}")
            parts = PurePosixPath(name).parts
            if any(part in FORBIDDEN_PARTS for part in parts):
                errors.append(f"ZIP: verbotene Datei/Ordner: {name}")
            suffix = PurePosixPath(name).suffix.lower()
            if suffix in FORBIDDEN_SUFFIXES or PurePosixPath(name).name == ".DS_Store":
                errors.append(f"ZIP: verbotene Datei: {name}")
            total_uncompressed += info.file_size
            total_compressed += info.compress_size
            if info.file_size > 0:
                if info.compress_size <= 0:
                    errors.append(f"ZIP: verdächtige Kompression (0 Bytes) für {name}")
                else:
                    ratio = info.file_size / info.compress_size
                    if ratio > MAX_COMPRESSION_RATIO:
                        errors.append(
                            f"ZIP: Kompressionsrate {ratio:.1f}:1 > {MAX_COMPRESSION_RATIO}:1 für {name}"
                        )
            names[name] = info
        if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
            errors.append(
                f"ZIP entpackt zu groß: {total_uncompressed} > {MAX_UNCOMPRESSED_BYTES} Bytes"
            )
        total_ratio = total_uncompressed / max(total_compressed, 1)
        if total_ratio > MAX_COMPRESSION_RATIO:
            errors.append(
                f"ZIP-Gesamtkompressionsrate {total_ratio:.1f}:1 > {MAX_COMPRESSION_RATIO}:1"
            )
        report.update({
            "files": len(entries),
            "uncompressed_bytes": total_uncompressed,
            "compressed_bytes": total_compressed,
            "ratio": round(total_ratio, 3),
            "limits": {
                "max_zip_bytes": MAX_ZIP_BYTES,
                "max_uncompressed_bytes": MAX_UNCOMPRESSED_BYTES,
                "max_entries": MAX_ENTRIES,
                "max_compression_ratio": MAX_COMPRESSION_RATIO,
            },
        })

        model_candidates = [n for n in names if PurePosixPath(n).name == "model.json"]
        if len(model_candidates) != 1:
            errors.append(
                f"ZIP muss genau eine model.json enthalten (gefunden: {len(model_candidates)})"
            )
            return errors, warnings, report
        model_name = model_candidates[0]
        model_parts = PurePosixPath(model_name).parts
        if len(model_parts) == 1:
            prefix = ""
        elif len(model_parts) == 2:
            prefix = model_parts[0] + "/"
        else:
            errors.append(
                f"model.json muss an der Wurzel oder in genau einem Top-Level-Ordner liegen: {model_name}"
            )
            return errors, warnings, report
        report["top_folder"] = model_parts[0] if len(model_parts) == 2 else ""
        if prefix:
            outside = [n for n in names if not n.startswith(prefix)]
            if outside:
                errors.append(
                    f"ZIP enthält Dateien außerhalb des Top-Level-Ordners {prefix}: {outside[:3]}"
                )
        rel_files = []
        for name in names:
            if prefix and not name.startswith(prefix):
                continue
            rel = name[len(prefix):] if prefix else name
            if rel == "model.json" or not rel:
                if rel != "model.json":
                    continue
            rel_files.append(rel)

        def read_bytes(rel):
            arcname = prefix + rel
            info = names.get(arcname)
            if info is None:
                return None
            return zf.read(info)

        try:
            manifest = json.loads(read_bytes("model.json").decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"model.json nicht lesbar: {exc}")
            return errors, warnings, report
        man_errors, man_warnings = validate_manifest(
            manifest, read_bytes, rel_files, Path(zip_path).name
        )
        errors.extend(man_errors)
        warnings.extend(man_warnings)
        errors.extend(_scan_package_texts(rel_files, read_bytes, Path(zip_path).name))
        report["manifest_id"] = manifest.get("id")
        report["manifest_version"] = manifest.get("version")
    return errors, warnings, report


def validate_path(path):
    path = Path(path)
    if path.is_dir():
        return validate_folder(path)
    return validate_zip(path)


def _is_json_clean(value, path="response"):
    errors = []
    if isinstance(value, float):
        if not math.isfinite(value):
            errors.append(f"{path}: nicht-endlicher Wert")
    elif isinstance(value, dict):
        for k, v in value.items():
            errors.extend(_is_json_clean(v, f"{path}.{k}"))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            errors.extend(_is_json_clean(v, f"{path}[{i}]"))
    return errors


def validate_response(response, manifest, request=None):
    errors = []
    if not isinstance(response, dict):
        return ["Response ist kein JSON-Objekt"]
    if response.get("schema") != "rhcharting.model-output":
        errors.append("Response schema muss 'rhcharting.model-output' sein")
    if response.get("schema_version") != 1:
        errors.append("Response schema_version muss 1 sein")
    if response.get("model_id") != manifest.get("id"):
        errors.append("Response model_id passt nicht zum Manifest")
    if response.get("model_version") != manifest.get("version"):
        errors.append("Response model_version passt nicht zum Manifest")
    errors.extend(_is_json_clean(response))

    outputs = response.get("outputs")
    if not isinstance(outputs, dict):
        return errors + ["Response outputs fehlt oder ist kein Objekt"]
    declared = manifest.get("outputs", [])
    declared_keys = [o["key"] for o in declared]
    if set(outputs.keys()) != set(declared_keys):
        errors.append(
            f"Response outputs Keys weichen ab: fehlend={sorted(set(declared_keys)-set(outputs))} "
            f"extra={sorted(set(outputs)-set(declared_keys))}"
        )
    bars = response.get("bars")
    if not isinstance(bars, int) or isinstance(bars, bool) or bars <= 0:
        errors.append("Response bars muss positive Ganzzahl sein")
        return errors
    if request is not None:
        req_bars = len(request.get("bars", []))
        if bars != req_bars:
            errors.append(f"Response bars={bars} != len(request.bars)={req_bars}")
    for key, values in outputs.items():
        if not isinstance(values, list):
            errors.append(f"Response outputs.{key} ist keine Liste")
            continue
        if len(values) != bars:
            errors.append(f"Response outputs.{key}: Länge {len(values)} != bars {bars}")

    valid_features = outputs.get("valid_features")
    valid_mask = None
    if isinstance(valid_features, list) and len(valid_features) == bars:
        if not all(isinstance(v, bool) for v in valid_features):
            errors.append("valid_features muss ausschließlich booleans enthalten")
        else:
            valid_mask = valid_features
            warmup = int(manifest.get("inputs", {}).get("warmup_bars", 0))
            prefix = valid_features[: min(warmup, bars)]
            if any(prefix):
                errors.append("valid_features muss in den Warmup-Bars false sein")

    probability_semantics = {"high_probability", "neutral_probability", "low_probability"}
    prob_keys = [
        o["key"] for o in declared if o.get("semantic") in probability_semantics
    ]
    for out in declared:
        key = out["key"]
        if key not in outputs:
            continue
        values = outputs[key]
        if not isinstance(values, list) or len(values) != bars:
            continue
        nullable = bool(out.get("nullable", False))
        kind = out.get("kind")
        semantic = out.get("semantic")
        allowed = out.get("values")
        value_range = out.get("range")
        for i, value in enumerate(values):
            is_valid = True if valid_mask is None else valid_mask[i]
            if value is None:
                if not nullable:
                    errors.append(f"{key}[{i}]: null ist nicht erlaubt (nullable=false)")
                continue
            if kind == "boolean":
                if not isinstance(value, bool):
                    errors.append(f"{key}[{i}]: muss boolean sein")
                continue
            if not _finite_number(value):
                errors.append(f"{key}[{i}]: muss endliche Zahl sein")
                continue
            if kind == "probability":
                if not (0.0 <= float(value) <= 1.0):
                    errors.append(f"{key}[{i}]: Wahrscheinlichkeit außerhalb [0,1]")
            if kind == "signal":
                if allowed is not None and value not in allowed:
                    errors.append(f"{key}[{i}]: Signal {value} nicht in {allowed}")
                if not isinstance(value, int) or isinstance(value, bool):
                    errors.append(f"{key}[{i}]: Signal muss int sein")
                if valid_mask is not None and not is_valid and value != 0:
                    errors.append(f"{key}[{i}]: Signal auf ungültiger Bar muss 0 sein")
            if value_range and kind in ("probability", "value"):
                if not (float(value_range[0]) <= float(value) <= float(value_range[1])):
                    errors.append(f"{key}[{i}]: Wert außerhalb range {value_range}")
        if valid_mask is not None:
            if kind == "probability":
                for i, is_valid in enumerate(valid_mask):
                    if not is_valid and values[i] is not None:
                        errors.append(f"{key}[{i}]: auf ungültiger Bar muss null stehen")
                    if is_valid and values[i] is None:
                        errors.append(f"{key}[{i}]: auf gültiger Bar darf nicht null stehen")
            if semantic == "confidence":
                for i, is_valid in enumerate(valid_mask):
                    if not is_valid and values[i] is not None:
                        errors.append(f"confidence[{i}]: auf ungültiger Bar muss null stehen")
                    if is_valid and values[i] is None:
                        errors.append(f"confidence[{i}]: auf gültiger Bar darf nicht null stehen")
                    if is_valid and prob_keys and all(
                        isinstance(outputs.get(k), list) and outputs[k][i] is not None
                        for k in prob_keys
                    ):
                        expected_conf = max(float(outputs[k][i]) for k in prob_keys)
                        if not math.isclose(float(values[i]), expected_conf, abs_tol=1e-6):
                            errors.append(f"confidence[{i}] != max(prob_*)")

    if valid_mask is not None and prob_keys:
        for i, is_valid in enumerate(valid_mask):
            if not is_valid:
                continue
            vals = [outputs.get(k, [None] * bars)[i] for k in prob_keys]
            if all(_finite_number(v) for v in vals):
                total = sum(float(v) for v in vals)
                if abs(total - 1.0) > 1e-4:
                    errors.append(f"prob_*[{i}]: Summe {total} weicht von 1 ab")
                probs_in_range = all(0.0 <= float(v) <= 1.0 for v in vals)
                if not probs_in_range:
                    errors.append(f"prob_*[{i}]: Wahrscheinlichkeit außerhalb [0,1]")

    warnings = response.get("warnings")
    if warnings is not None:
        if not isinstance(warnings, list) or not all(isinstance(w, str) for w in warnings):
            errors.append("Response warnings muss Liste von Strings sein")
    meta = response.get("meta")
    if meta is not None and not isinstance(meta, dict):
        errors.append("Response meta muss Objekt sein")
    if valid_mask is not None and outputs.get("valid_features") is None:
        errors.append("Response outputs.valid_features fehlt")
    errors.extend(scan_text_for_leaks(json.dumps(response, ensure_ascii=False), "response"))
    return errors


def compare_responses(expected, actual, manifest):
    errors = []
    tolerance = manifest.get("verification", {}).get("tolerance", {})
    prob_tol = float(tolerance.get("probability_abs", 1e-4))
    value_tol = float(tolerance.get("value_abs", 1e-6))
    signal_exact = bool(tolerance.get("signal_exact", True))
    for field in ("schema", "schema_version", "model_id", "model_version", "bars"):
        if expected.get(field) != actual.get(field):
            errors.append(f"Response {field} weicht ab")
    exp_outputs = expected.get("outputs", {})
    act_outputs = actual.get("outputs", {})
    if list(exp_outputs.keys()) != list(act_outputs.keys()) and set(exp_outputs) != set(act_outputs):
        errors.append("Response output-Keys weichen ab")
        return errors
    for out in manifest.get("outputs", []):
        key = out["key"]
        if key not in exp_outputs or key not in act_outputs:
            continue
        exp_vals = exp_outputs[key]
        act_vals = act_outputs[key]
        if len(exp_vals) != len(act_vals):
            errors.append(f"{key}: Länge weicht ab")
            continue
        kind = out.get("kind")
        for i, (e, a) in enumerate(zip(exp_vals, act_vals)):
            if (e is None) != (a is None):
                errors.append(f"{key}[{i}]: null-Muster weicht ab")
                continue
            if e is None:
                continue
            if kind == "probability":
                if abs(float(e) - float(a)) > prob_tol:
                    errors.append(f"{key}[{i}]: Abweichung > {prob_tol}")
            elif kind == "value":
                if abs(float(e) - float(a)) > value_tol:
                    errors.append(f"{key}[{i}]: Abweichung > {value_tol}")
            else:
                if signal_exact and e != a:
                    errors.append(f"{key}[{i}]: exakter Wert weicht ab ({e} != {a})")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate RHCharting Model Package v1")
    parser.add_argument("path", help="package folder or ZIP")
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    errors, warnings, report = validate_path(args.path)
    if args.as_json:
        print(json.dumps({"ok": not errors, "errors": errors, "warnings": warnings,
                          "report": report}, ensure_ascii=False, indent=2))
    else:
        status = "OK" if not errors else "FEHLER"
        print(f"[{status}] {args.path}")
        if report.get("kind") == "zip":
            print(
                f"  Dateien={report.get('files')} ZIP={report.get('zip_bytes')} B "
                f"entpackt={report.get('uncompressed_bytes')} B "
                f"Ratio={report.get('ratio')}:1 Top-Ordner={report.get('top_folder')!r}"
            )
        else:
            print(
                f"  Dateien={report.get('files')} Größe={report.get('uncompressed_bytes')} B"
            )
        for warning in warnings:
            print(f"  WARNUNG: {warning}")
        for error in errors:
            print(f"  FEHLER: {error}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
