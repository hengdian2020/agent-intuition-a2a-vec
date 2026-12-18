"""M3 Qoder R1/C4: runtime sha256 integrity gate (fail-closed).

The calculator, the shadow auditor and any caller that needs the M3 guarantees
must prove that the frozen inputs it reasons over are byte-identical to their
declared hashes.  Three layers are checked:

* ``m3/integrity_manifest.json`` -- explicit ``path -> sha256`` entries for
  key dependencies (spec, calibration.json, BASELINE.lock, anchor).
* ``m3/BASELINE_ANCHOR.json`` -- an out-of-lock anchor which pins the actual
  ``BASELINE.lock`` bytes and the baseline spec bytes.  The anchor file itself
  is pinned by :data:`BASELINE_ANCHOR_SHA256` in this module, so editing both
  the lock and the manifest is still detected.
* ``BASELINE.lock`` -- its own ``spec_file`` / ``spec_sha256`` registration,
  which must agree with the file on disk and with the anchor.

All reads are single-pass and guarded by before/after ``stat`` signatures
(inode/device/size/mtime_ns).  A file changing during the read raises
``FILE_CHANGED_DURING_READ`` rather than letting a hash describe an older
version and a parser consume a newer one (TOCTOU).

Any missing file, unreadable manifest or hash mismatch raises
:class:`IntegrityError` (code carries the machine-readable reason).  There is
no warning-only mode and no "best effort" pass.
"""

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MANIFEST_PATH = Path(__file__).resolve().parent / "integrity_manifest.json"
DEFAULT_ANCHOR_PATH = Path(__file__).resolve().parent / "BASELINE_ANCHOR.json"

# Root of trust for the out-of-lock anchor.  Changing the anchor is a
# baseline change and therefore requires a code review, not a data edit.
BASELINE_ANCHOR_SHA256 = "474392115d51cdf0372a7ee211b3a4230b21a47ef693665abf86bab0bb0b9a7c"

# Keep the default dependency set (including calibration) bound to this code version.
DEFAULT_MANIFEST_SHA256 = "394176b12da2d9c8861bb4dc04c99e78058e584fff8d78b98c1199ee0d43fe47"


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


def _stat_signature(stat_result: os.stat_result) -> tuple:
    return (
        stat_result.st_dev,
        stat_result.st_ino,
        stat_result.st_size,
        stat_result.st_mtime_ns,
    )


def read_bytes_stable(path: Union[str, Path]) -> bytes:
    """Read one file and reject a concurrent replacement/modification.

    The same bytes are hashed and parsed by callers; no second open is needed.
    """
    target = Path(path)
    try:
        before = os.stat(str(target))
    except OSError:
        raise IntegrityError("MISSING_DEPENDENCY", target)
    try:
        with open(str(target), "rb") as handle:
            data = handle.read()
        after = os.stat(str(target))
    except OSError as exc:
        raise IntegrityError("UNREADABLE_DEPENDENCY", target, str(exc))
    if _stat_signature(before) != _stat_signature(after):
        raise IntegrityError("FILE_CHANGED_DURING_READ", target)
    return data


def sha256_file(path: Union[str, Path]) -> str:
    """Hash a file from the exact bytes captured by one stable read."""
    return hashlib.sha256(read_bytes_stable(path)).hexdigest()


def _parse_baseline_bytes(data: bytes, path: Union[str, Path]) -> Dict[str, str]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise IntegrityError("BASELINE_LOCK_UNREADABLE", path, str(exc))
    entries: Dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        entries[key.strip()] = value.strip()
    return entries


def load_baseline_lock(lock_path: Union[str, Path]) -> Dict[str, str]:
    """Parse the simple ``key: value`` BASELINE.lock registry."""
    path = Path(lock_path)
    if not path.is_file():
        raise IntegrityError("BASELINE_LOCK_MISSING", path)
    return _parse_baseline_bytes(read_bytes_stable(path), path)


def verify_baseline_anchor(
    anchor_path: Optional[Union[str, Path]] = None,
    expected_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify the out-of-lock anchor against its code-pinned hash."""
    path = Path(anchor_path) if anchor_path is not None else DEFAULT_ANCHOR_PATH
    if not path.is_file():
        raise IntegrityError("BASELINE_ANCHOR_MISSING", path)
    data = read_bytes_stable(path)
    actual = hashlib.sha256(data).hexdigest()
    expected = expected_sha256 if expected_sha256 is not None else BASELINE_ANCHOR_SHA256
    if not expected or actual.lower() != expected.lower():
        raise IntegrityError(
            "BASELINE_ANCHOR_SHA256_MISMATCH",
            path,
            "expected=%s actual=%s" % (expected, actual),
        )
    try:
        anchor = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise IntegrityError("BASELINE_ANCHOR_INVALID", path, str(exc))
    if not isinstance(anchor, dict):
        raise IntegrityError("BASELINE_ANCHOR_INVALID", path, "root must be an object")
    for key in ("lock_sha256", "spec_sha256"):
        value = anchor.get(key)
        if not isinstance(value, str) or len(value) != 64:
            raise IntegrityError("BASELINE_ANCHOR_INVALID", path, "bad %s" % key)
    anchor["anchor_sha256"] = actual
    return anchor


def _resource(root, relative):
    # Installed wheels keep the locked spec inside a2a_vec. Never fall back
    # to a shipped copy for an explicitly supplied external project tree.
    packaged = Path(__file__).resolve().parents[1] / "resources"
    if (root.resolve()==DEFAULT_PROJECT_ROOT and str(relative)=="a2a_vec_v1_0_2_final.md"
            and packaged.is_dir()):
        return (packaged / relative).resolve()
    return (root / relative).resolve()


def verify_baseline_registry(
    lock_path: Union[str, Path],
    project_root: Optional[Union[str, Path]] = None,
    anchor_path: Optional[Union[str, Path]] = None,
    expected_anchor_sha256: Optional[str] = None,
    lock_bytes: Optional[bytes] = None,
    require_anchor: bool = False,
) -> Dict[str, Any]:
    """Verify the spec file and, when required, the out-of-lock anchor.

    ``lock_bytes`` lets :func:`verify_dependencies` reuse the exact bytes it
    already hashed, eliminating a lock-file TOCTOU window.  Direct callers
    which do not need the anchor can keep the historical two-layer behaviour
    by leaving ``require_anchor=False``; the production gate always sets it.
    """
    root = Path(project_root) if project_root is not None else DEFAULT_PROJECT_ROOT
    path = Path(lock_path)
    if lock_bytes is None and not path.is_file():
        raise IntegrityError("BASELINE_LOCK_MISSING", path)
    data = lock_bytes if lock_bytes is not None else read_bytes_stable(path)
    lock_sha = hashlib.sha256(data).hexdigest()
    entries = _parse_baseline_bytes(data, path)

    anchor = None
    if require_anchor:
        anchor = verify_baseline_anchor(anchor_path, expected_anchor_sha256)
        if lock_sha.lower() != anchor["lock_sha256"].lower():
            raise IntegrityError(
                "BASELINE_LOCK_SHA256_MISMATCH",
                path,
                "anchor=%s actual=%s" % (anchor["lock_sha256"], lock_sha),
            )

    spec_file = entries.get("spec_file")
    declared = entries.get("spec_sha256")
    if not spec_file or not declared:
        raise IntegrityError("BASELINE_LOCK_INCOMPLETE", path)
    target = _resource(root,spec_file)
    try:
        target.relative_to(root.resolve())
    except ValueError:
        raise IntegrityError("BASELINE_PATH_ESCAPE", target)
    if not target.is_file():
        raise IntegrityError("MISSING_DEPENDENCY", target)
    actual = sha256_file(target)
    if actual.lower() != declared.lower():
        raise IntegrityError(
            "BASELINE_SPEC_SHA256_MISMATCH",
            target,
            "declared=%s actual=%s" % (declared, actual),
        )
    if anchor is not None and actual.lower() != anchor["spec_sha256"].lower():
        raise IntegrityError(
            "BASELINE_ANCHOR_SPEC_SHA256_MISMATCH",
            target,
            "anchor=%s actual=%s" % (anchor["spec_sha256"], actual),
        )
    return {
        "lock": str(path),
        "lock_sha256": lock_sha,
        "spec_file": str(target),
        "declared": declared,
        "actual": actual,
        "anchor": anchor,
        "ok": True,
    }


def load_manifest(manifest_path: Union[str, Path]) -> Dict[str, Any]:
    path = Path(manifest_path)
    if not path.is_file():
        raise IntegrityError("MANIFEST_MISSING", path)
    try:
        raw = read_bytes_stable(path)
        if path.resolve() == DEFAULT_MANIFEST_PATH.resolve():
            if hashlib.sha256(raw).hexdigest() != DEFAULT_MANIFEST_SHA256:
                raise IntegrityError("MANIFEST_SHA256_MISMATCH", path)
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError) as exc:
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
    anchor_path: Optional[Union[str, Path]] = None,
    expected_anchor_sha256: Optional[str] = None,
) -> Dict[str, Any]:
    """Recompute every declared hash; raise on the first mismatch.

    Each file is read once and the exact bytes are hashed.  The BASELINE.lock
    bytes are then passed to the baseline parser, so a concurrent lock edit
    cannot make the hash and the parsed values describe different bytes.
    """
    root = Path(project_root) if project_root is not None else DEFAULT_PROJECT_ROOT
    manifest_file = (
        Path(manifest_path) if manifest_path is not None else DEFAULT_MANIFEST_PATH
    )
    manifest = load_manifest(manifest_file)

    verified: List[Dict[str, Any]] = []
    baseline_entry_path: Optional[Path] = None
    baseline_bytes: Optional[bytes] = None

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
        target = _resource(root,relative)
        try:
            target.relative_to(root.resolve())
        except ValueError:
            raise IntegrityError("MANIFEST_PATH_ESCAPE", target)

        if not target.is_file():
            raise IntegrityError("MISSING_DEPENDENCY", target)
        data = read_bytes_stable(target)
        actual = hashlib.sha256(data).hexdigest()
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
            baseline_bytes = data

    baseline_receipt = None
    if verify_baseline_lock:
        if baseline_entry_path is None:
            raise IntegrityError("BASELINE_LOCK_NOT_DECLARED", manifest_file)
        baseline_receipt = verify_baseline_registry(
            baseline_entry_path,
            root,
            anchor_path=anchor_path,
            expected_anchor_sha256=expected_anchor_sha256,
            lock_bytes=baseline_bytes,
            require_anchor=True,
        )

    return {
        "ok": True,
        "manifest": str(manifest_file),
        "verified": verified,
        "baseline": baseline_receipt,
        "policy": "R1_FAIL_CLOSED",
    }
