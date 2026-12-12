"""Kollisionsgeschütztes Erstellen von Run-Snapshots für A28."""

from __future__ import annotations

import ctypes
import errno
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Mapping

from config import config_json, validate_config


EXPERIMENT_DIR = Path(__file__).resolve().parent
RUNS_BASE = EXPERIMENT_DIR / "runs"
SOURCE_MANIFEST_NAME = "source_manifest.json"
RUN_CONFIG_NAME = "effective_config.json"
CODE_SNAPSHOT_DIR = "code_snapshot"
CODE_SNAPSHOT_MANIFEST = "code_snapshot_manifest.json"
REQUIRED_SNAPSHOT_FILES = {
    "config.py",
    "cli.py",
    "run_isolation.py",
    "config_schema.json",
    "write_source_manifest.py",
    SOURCE_MANIFEST_NAME,
}


class SnapshotIntegrityError(ValueError):
    """Ein gespeicherter Code-Snapshot fehlt oder weicht von seinen Hashes ab."""


class SourceManifestIntegrityError(ValueError):
    """Das statische Quellcode-Manifest passt nicht zum aktuellen Codeversuch."""


def _repository_root() -> Path:
    for candidate in EXPERIMENT_DIR.parents:
        if (candidate / ".git").exists():
            return candidate
    return EXPERIMENT_DIR


def build_source_manifest() -> dict[str, Any]:
    """Erstellt Revisions- und SHA-256-Nachweis für die Codeversuchsdateien."""
    file_hashes = {}
    for path in sorted(EXPERIMENT_DIR.rglob("*")):
        relative = path.relative_to(EXPERIMENT_DIR)
        if (
            relative.as_posix() == SOURCE_MANIFEST_NAME
            or "__pycache__" in relative.parts
            or "runs" in relative.parts
            or path.suffix == ".pyc"
        ):
            continue
        if path.is_symlink():
            raise ValueError(f"Quellcode-Manifest enthält einen Symlink: {relative}")
        if not path.is_file():
            continue
        file_hashes[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()

    repository_root = _repository_root()
    try:
        revision = subprocess.run(
            ["git", "-C", str(repository_root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        revision = None
    try:
        dirty_result = subprocess.run(
            [
                "git",
                "-C",
                str(repository_root),
                "status",
                "--porcelain",
                "--untracked-files=all",
                "--",
                str(EXPERIMENT_DIR.relative_to(repository_root)),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        dirty = bool(dirty_result.stdout.strip())
    except (OSError, subprocess.CalledProcessError, ValueError):
        dirty = None

    return {
        "git_revision": revision,
        "git_worktree_dirty": dirty,
        "files": file_hashes,
        "effective_config_note": (
            "Paket 1 startet keinen Experimentlauf; jede Laufkonfiguration wird "
            "vollständig in effective_config.json des jeweiligen Run-Verzeichnisses "
            "gespeichert."
        ),
        "hash_scope_excludes": [
            SOURCE_MANIFEST_NAME,
            "runs/",
            "__pycache__/",
            "*.pyc",
        ],
    }


def _validate_run_id(run_id: str) -> None:
    if (
        not isinstance(run_id, str)
        or not run_id
        or run_id in {".", ".."}
        or "/" in run_id
        or "\\" in run_id
        or "\x00" in run_id
    ):
        raise ValueError("run_id muss ein einzelner, nichtleerer Verzeichnisname sein.")


def _canonical_runs_root(runs_root: str | Path) -> Path:
    supplied = Path(runs_root)
    if ".." in supplied.parts:
        raise ValueError("runs_root darf keine Traversal-Komponente '..' enthalten.")
    candidate = supplied if supplied.is_absolute() else EXPERIMENT_DIR / supplied
    candidate = Path(os.path.abspath(candidate))
    try:
        relative = candidate.relative_to(RUNS_BASE)
    except ValueError as error:
        raise ValueError(
            "runs_root muss kanonisch innerhalb EXPERIMENT_DIR/runs liegen."
        ) from error

    current = RUNS_BASE
    components = [current]
    for part in relative.parts:
        current = current / part
        components.append(current)
    for component in components:
        if component.is_symlink():
            raise ValueError(f"Symlink-Komponente in runs_root ist unzulässig: {component}")
        if component.exists() and not component.is_dir():
            raise ValueError(f"runs_root-Komponente ist kein Verzeichnis: {component}")

    canonical = candidate.resolve(strict=False)
    if canonical != candidate:
        raise ValueError("runs_root muss kanonisch und symlinkfrei sein.")
    return canonical


def _collect_source_files() -> dict[str, bytes]:
    files = {}
    for path in sorted(EXPERIMENT_DIR.rglob("*")):
        relative = path.relative_to(EXPERIMENT_DIR)
        if (
            "runs" in relative.parts
            or "__pycache__" in relative.parts
            or path.suffix == ".pyc"
        ):
            continue
        if path.is_symlink():
            raise ValueError(f"Code-Snapshot enthält einen Symlink: {relative}")
        if path.is_file():
            files[relative.as_posix()] = path.read_bytes()

    missing = sorted(REQUIRED_SNAPSHOT_FILES - set(files))
    if missing:
        raise ValueError(
            "Code-Snapshot-Quellen fehlen: " + ", ".join(missing)
        )
    return files


def _validate_source_manifest(files: Mapping[str, bytes]) -> dict[str, Any]:
    try:
        manifest = json.loads(files[SOURCE_MANIFEST_NAME])
    except (KeyError, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise SourceManifestIntegrityError(
            "source_manifest.json fehlt oder ist nicht lesbar."
        ) from error
    if not isinstance(manifest, dict):
        raise SourceManifestIntegrityError("source_manifest.json muss ein JSON-Objekt sein.")
    declared_files = manifest.get("files")
    if not isinstance(declared_files, dict):
        raise SourceManifestIntegrityError(
            "source_manifest.json enthält kein Quellcode-Hashobjekt."
        )
    if "git_revision" not in manifest or not (
        manifest["git_revision"] is None
        or isinstance(manifest["git_revision"], str)
    ):
        raise SourceManifestIntegrityError("git_revision im source_manifest ist ungültig.")
    dirty = manifest.get("git_worktree_dirty")
    if "git_worktree_dirty" not in manifest or (
        dirty is not None and not isinstance(dirty, bool)
    ):
        raise SourceManifestIntegrityError(
            "git_worktree_dirty im source_manifest ist ungültig."
        )

    actual_files = {
        name: hashlib.sha256(contents).hexdigest()
        for name, contents in files.items()
        if name != SOURCE_MANIFEST_NAME
    }
    declared_names = set(declared_files)
    actual_names = set(actual_files)
    missing = sorted(declared_names - actual_names)
    additional = sorted(actual_names - declared_names)
    mismatched = sorted(
        name
        for name in declared_names & actual_names
        if not isinstance(declared_files[name], str)
        or declared_files[name] != actual_files[name]
    )
    if missing or additional or mismatched:
        raise SourceManifestIntegrityError(
            "source_manifest.json ist veraltet: "
            f"fehlende Quellen={missing}, zusätzliche Quellen={additional}, "
            f"Hashabweichungen={mismatched}"
        )
    return manifest


def _snapshot_manifest(files: Mapping[str, bytes]) -> dict[str, Any]:
    try:
        source_manifest = json.loads(files[SOURCE_MANIFEST_NAME])
    except (KeyError, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError("source_manifest.json ist nicht lesbar.") from error
    return {
        "git_revision": source_manifest.get("git_revision"),
        "git_worktree_dirty": source_manifest.get("git_worktree_dirty"),
        "files": {
            name: hashlib.sha256(contents).hexdigest()
            for name, contents in sorted(files.items())
        },
    }


def _write_staged_file(path: Path, contents: bytes) -> None:
    with path.open("xb") as snapshot:
        snapshot.write(contents)
    path.chmod(0o444)


def _publish_directory(staging_path: Path, run_path: Path) -> None:
    """Veröffentlicht atomar, ohne ein bereits vorhandenes Ziel zu ersetzen."""
    libc = ctypes.CDLL(None, use_errno=True)
    renameat2 = getattr(libc, "renameat2", None)
    if renameat2 is None:
        raise OSError("Atomare Veröffentlichung ohne Überschreiben ist nicht verfügbar.")
    renameat2.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]
    renameat2.restype = ctypes.c_int
    result = renameat2(
        -100,
        os.fsencode(staging_path),
        -100,
        os.fsencode(run_path),
        1,  # RENAME_NOREPLACE
    )
    if result == 0:
        return
    error_number = ctypes.get_errno()
    if error_number in (errno.EEXIST, errno.ENOTEMPTY):
        raise FileExistsError(error_number, os.strerror(error_number), str(run_path))
    raise OSError(error_number, os.strerror(error_number), str(run_path))


def _ensure_runs_root(root: Path) -> list[Path]:
    created = []
    relative = root.relative_to(RUNS_BASE)
    current = RUNS_BASE
    try:
        for component in (None, *relative.parts):
            if component is not None:
                current = current / component
            if current.is_symlink():
                raise ValueError(
                    f"Symlink-Komponente in runs_root ist unzulässig: {current}"
                )
            if current.exists():
                if not current.is_dir():
                    raise ValueError(
                        f"runs_root-Komponente ist kein Verzeichnis: {current}"
                    )
                continue
            current.mkdir()
            created.append(current)
            if current.resolve(strict=True) != current:
                raise ValueError(
                    f"runs_root wurde nicht kanonisch angelegt: {current}"
                )
    except Exception:
        _remove_empty_created_roots(created)
        raise
    return created


def _remove_empty_created_roots(created: list[Path]) -> None:
    for directory in reversed(created):
        try:
            directory.rmdir()
        except OSError:
            pass


def _validate_snapshot_path(relative: str) -> Path:
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise SnapshotIntegrityError(f"Ungültiger Snapshot-Pfad: {relative}")
    return path


def verify_code_snapshot(run_path: str | Path) -> dict[str, Any]:
    """Prüft Inhalt, Vollständigkeit und SHA-256-Hashes eines Run-Codearchivs."""
    run_path = Path(run_path)
    archive = run_path / CODE_SNAPSHOT_DIR
    manifest_path = run_path / CODE_SNAPSHOT_MANIFEST
    if manifest_path.is_symlink() or archive.is_symlink():
        raise SnapshotIntegrityError("Code-Snapshot enthält einen Symlink.")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise SnapshotIntegrityError(f"Code-Snapshot-Manifest ist nicht lesbar: {error}") from error
    expected = manifest.get("files")
    if not isinstance(expected, dict):
        raise SnapshotIntegrityError("Code-Snapshot-Manifest enthält keine Dateihashes.")

    actual_paths = {
        path.relative_to(archive).as_posix()
        for path in archive.rglob("*")
        if path.is_file()
    } if archive.is_dir() else set()
    if actual_paths != set(expected):
        missing = sorted(set(expected) - actual_paths)
        unexpected = sorted(actual_paths - set(expected))
        raise SnapshotIntegrityError(
            f"Code-Snapshot-Dateiliste weicht ab; fehlend={missing}, zusätzlich={unexpected}"
        )
    for name, expected_hash in expected.items():
        relative = _validate_snapshot_path(name)
        snapshot_file = archive / relative
        if snapshot_file.is_symlink():
            raise SnapshotIntegrityError(f"Code-Snapshot-Datei ist ein Symlink: {name}")
        actual_hash = hashlib.sha256(snapshot_file.read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            raise SnapshotIntegrityError(f"SHA-256-Abweichung im Code-Snapshot: {name}")
    return manifest


def create_run_directory(
    runs_root: str | Path,
    run_id: str,
    effective_config: Mapping[str, Any],
) -> Path:
    """Staged einen vollständigen Run und veröffentlicht ihn atomar ohne Überschreiben."""
    _validate_run_id(run_id)
    validated_config = validate_config(effective_config)
    run_root = _canonical_runs_root(runs_root)
    run_path = run_root / run_id
    if run_path.is_symlink() or run_path.exists():
        raise FileExistsError(f"Run-Pfad existiert bereits: {run_path}")

    config_snapshot = config_json(validated_config).encode("utf-8")
    source_files = _collect_source_files()
    _validate_source_manifest(source_files)
    code_manifest = json.dumps(
        _snapshot_manifest(source_files),
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    ).encode("utf-8") + b"\n"

    created_roots = _ensure_runs_root(run_root)
    staging_path = None
    published = False
    try:
        if run_path.is_symlink() or run_path.exists():
            raise FileExistsError(f"Run-Pfad existiert bereits: {run_path}")
        if _canonical_runs_root(run_root) != run_root:
            raise ValueError("runs_root änderte sich während der Run-Erstellung.")
        staging_path = Path(tempfile.mkdtemp(
            prefix=f".{run_id}.staging-",
            dir=run_root,
        ))
        _write_staged_file(staging_path / RUN_CONFIG_NAME, config_snapshot)
        archive = staging_path / CODE_SNAPSHOT_DIR
        archive.mkdir()
        for name, contents in sorted(source_files.items()):
            relative = _validate_snapshot_path(name)
            destination = archive / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            _write_staged_file(destination, contents)
        _write_staged_file(
            staging_path / CODE_SNAPSHOT_MANIFEST,
            code_manifest,
        )
        verify_code_snapshot(staging_path)
        _publish_directory(staging_path, run_path)
        published = True
        return run_path
    finally:
        if staging_path is not None and staging_path.exists():
            shutil.rmtree(staging_path)
        if not published:
            _remove_empty_created_roots(created_roots)


def write_source_manifest() -> Path:
    """Erzeugt oder aktualisiert atomar den SHA-256-/Git-Nachweis des Codeversuchs."""
    manifest_path = EXPERIMENT_DIR / SOURCE_MANIFEST_NAME
    payload = json.dumps(
        build_source_manifest(),
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
    ) + "\n"
    if manifest_path.is_symlink():
        raise ValueError(f"source_manifest.json darf kein Symlink sein: {manifest_path}")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".source_manifest.staging-",
        dir=EXPERIMENT_DIR,
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as temporary_file:
            temporary_file.write(payload.encode("utf-8"))
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        temporary_path.chmod(0o444)
        os.replace(temporary_path, manifest_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    return manifest_path
