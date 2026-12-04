"""M3 Qoder R1: runtime sha256 integrity gate (fail-closed).

The calculator, the shadow auditor and any caller that needs the M3 guarantees
must prove that the frozen inputs it reasons over are byte-identical to their
declared hashes.  Two registries are checked:

* ``m3/integrity_manifest.json`` -- explicit ``path -> sha256`` entries for
  key dependencies (spec, calibration.json, BASELINE.lock).
* ``BASELINE.lock`` -- its own ``spec_file`` / ``spec_sha256`` registration,
  which must agree with the file on disk.

Any missing file, unreadable manifest or hash mismatch raises
:class:`IntegrityError` (code carries the machine-readable reason).  There is
no warning-only mode and no "best effort" pass.
"""

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST_PATH = Path(__file__).resolve().parent / "integrity_manifest.json"

_CHUNK = 1024 * 1024


class IntegrityError(RuntimeError):
    """A declared dependency hash does not match reality (fail-closed)."""

    def __init__(self, code: str, path: Optional[Union[str, Path]] = None,
                 detail: str = "") -> None:
        self.code = code
        self.path = None if path is None else str(path)
        message = code
        if path is not None:
            message += ":%s" % path
        if detail:
            message += " (%s)" % detail
        super().__init__(message)


def sha256_file(path: Union[str, Path]) -> str:
    """Hash a file with ``hashlib.sha256`` (streamed, binary, no normalization)."""
    digest = hashlib.sha256()
    with open(str(path), "rb") as handle:
        while True:
            chunk = handle.read(_CHUNK)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def load_baseline_lock(lock_path: Union[str, Path]) -> Dict[str, str]:
    """Parse the simple ``key: value`` BASELINE.lock registry."""
    path = Path(lock_path)
    if not path.is_file():
        raise IntegrityError("BASELINE_LOCK_MISSING", path)
    entries: Dict[str, str] = {}
    try:
        with open(str(path), "r", encoding="utf-8") as handle:
            for raw in handle:
                line = raw.strip()
                if not line or line.startswith("#") or ":" not in line:
                    continue
                key, value = line.split(":", 1)
                entries[key.strip()] = value.strip()
    except OSError as exc:
        raise IntegrityError("BASELINE_LOCK_UNREADABLE", path, str(exc))
    return entries


def verify_baseline_registry(
    lock_path: Union[str, Path],
    project_root: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Verify the spec file registered inside BASELINE.lock against its hash."""
    root = Path(project_root) if project_root is not None else DEFAULT_PROJECT_ROOT
    entries = load_baseline_lock(lock_path)

    spec_file = entries.get("spec_file")
    declared = entries.get("spec_sha256")
    if not spec_file or not declared:
        raise IntegrityError("BASELINE_LOCK_INCOMPLETE", lock_path)
    target = Path(spec_file)
    if not target.is_absolute():
        target = root / target
    if not target.is_file():
        raise IntegrityError("MISSING_DEPENDENCY", target)
    actual = sha256_file(target)
    if actual.lower() != declared.lower():
        raise IntegrityError(
            "BASELINE_SPEC_SHA256_MISMATCH",
            target,
            "declared=%s actual=%s" % (declared, actual),
        )
    return {
        "lock": str(lock_path),
        "spec_file": str(target),
        "declared": declared,
        "actual": actual,
        "ok": True,
    }


def load_manifest(manifest_path: Union[str, Path]) -> Dict[str, Any]:
    path = Path(manifest_path)
    if not path.is_file():
        raise IntegrityError("MANIFEST_MISSING", path)
    try:
        with open(str(path), "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise IntegrityError("MANIFEST_UNREADABLE", path, str(exc))
    if not isinstance(data, dict):
        raise IntegrityError("MANIFEST_INVALID", path, "root must be an object")
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise IntegrityError("MANIFEST_EMPTY", path)
    return data


def verify_dependencies(
    manifest_path: Optional[Union[str, Path]] = None,
    project_root: Optional[Union[str, Path]] = None,
    verify_baseline_lock: bool = True,
) -> Dict[str, Any]:
    """Recompute every declared hash; raise on the first mismatch.

    Returns a receipt with the verified entries and the BASELINE.lock check.
    An empty manifest, a malformed entry or an absolute path escape all fail
    closed instead of being skipped.
    """
    root = Path(project_root) if project_root is not None else DEFAULT_PROJECT_ROOT
    manifest_file = (
        Path(manifest_path) if manifest_path is not None else DEFAULT_MANIFEST_PATH
    )
    manifest = load_manifest(manifest_file)

    verified: List[Dict[str, Any]] = []
    baseline_entry_path: Optional[Path] = None

    for entry in manifest["files"]:
        if not isinstance(entry, dict):
            raise IntegrityError("MANIFEST_ENTRY_INVALID", manifest_file)
        raw_path = entry.get("path")
        declared = entry.get("sha256")
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise IntegrityError("MANIFEST_ENTRY_INVALID", manifest_file)
        if not isinstance(declared, str) or len(declared) != 64:
            raise IntegrityError(
                "MANIFEST_ENTRY_INVALID", manifest_file, "bad sha256 for %s" % raw_path
            )

        relative = Path(raw_path)
        if relative.is_absolute():
            raise IntegrityError("MANIFEST_PATH_ABSOLUTE", relative)
        target = (root / relative).resolve()
        try:
            target.relative_to(root.resolve())
        except ValueError:
            raise IntegrityError("MANIFEST_PATH_ESCAPE", target)

        if not target.is_file():
            raise IntegrityError("MISSING_DEPENDENCY", target)
        actual = sha256_file(target)
        if actual.lower() != declared.lower():
            raise IntegrityError(
                "SHA256_MISMATCH",
                target,
                "declared=%s actual=%s" % (declared, actual),
            )
        role = entry.get("role") or ""
        verified.append(
            {
                "path": str(relative),
                "role": role,
                "sha256": actual,
            }
        )
        if role == "baseline_lock" or relative.name == "BASELINE.lock":
            baseline_entry_path = target

    baseline_receipt = None
    if verify_baseline_lock:
        if baseline_entry_path is None:
            raise IntegrityError("BASELINE_LOCK_NOT_DECLARED", manifest_file)
        baseline_receipt = verify_baseline_registry(baseline_entry_path, root)

    return {
        "ok": True,
        "manifest": str(manifest_file),
        "verified": verified,
        "baseline": baseline_receipt,
        "policy": "R1_FAIL_CLOSED",
    }
