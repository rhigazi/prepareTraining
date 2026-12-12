"""Erzeugt einen SHA-256-Nachweis für diesen isolierten Codeversuch."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


EXPERIMENT_DIR = Path(__file__).resolve().parent
MANIFEST_NAME = "source_manifest.json"
READ_ONLY_GENERATOR_SOURCES = {
    "annotate_extremes.py": "59712eaf11bd3503253f327230da209944ca93cd8a072495cdcbd50133194a13",
    "ml4t_features.py": "ec1ccdb8b2c8c4047b73869b78fe4f900f44dd2b9664fc877274493ebe035a5e",
    "prepare_sma5_data.py": "104cd2df30c9e60105575e4f5a555865465f5c14b2b271b0a0911ec44aa13096",
}


def build_manifest() -> dict[str, object]:
    files = {}
    for path in sorted(EXPERIMENT_DIR.rglob("*")):
        relative = path.relative_to(EXPERIMENT_DIR)
        if (
            not path.is_file()
            or path.is_symlink()
            or relative.as_posix() == MANIFEST_NAME
            or "__pycache__" in relative.parts
            or path.suffix in {".pyc", ".pyo"}
            or "generated" in relative.parts
        ):
            continue
        files[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()

    schema = json.loads(
        (EXPERIMENT_DIR / "profile_schema_snapshot.json").read_text(encoding="utf-8")
    )
    return {
        "package": "A28 Paket 2 — Profile, Zeiteinheiten, Splits und Holdout",
        "files": files,
        "reference_schemas": {
            profile: {
                "path": details["source"],
                "sha256": details["source_sha256"],
            }
            for profile, details in schema["profiles"].items()
        },
        "read_only_generator_apis": {
            path: {"sha256": digest}
            for path, digest in sorted(READ_ONLY_GENERATOR_SOURCES.items())
        },
        "excluded": ["source_manifest.json", "generated/", "__pycache__/", "*.pyc"],
        "data_processing": "none",
    }


def write_manifest() -> Path:
    target = EXPERIMENT_DIR / MANIFEST_NAME
    if target.is_symlink():
        raise ValueError(f"Manifest darf kein Symlink sein: {target}")
    payload = json.dumps(
        build_manifest(),
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    ) + "\n"
    with target.open("x", encoding="utf-8") as manifest_file:
        manifest_file.write(payload)
    return target


if __name__ == "__main__":
    print(write_manifest())
