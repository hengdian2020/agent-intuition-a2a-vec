#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate/verify PUBLIC_PATH_ALLOWLIST v3.

Dir hash algorithm (exact, reproducible):
  - enumerate all regular files under the directory, recursively;
  - ignore symlinks and non-regular files;
  - sort by POSIX relative path, ascending by Unicode code point (UTF-8 bytes);
  - for each file F:
        H.update(relpath.encode("utf-8"))
        H.update(b"\x00")
        H.update(sha256(F bytes).digest())
  - empty directory: H = sha256(b"")
  - no separator between entries beyond the per-entry NUL;
  - no leading "./" or "/" in relpath; POSIX "/" separators.
File hash: direct sha256 of file bytes.
Absent path: null.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_sha(root: Path):
    h = hashlib.sha256()
    n = 0
    for f in sorted((p for p in root.rglob("*") if p.is_file() and not p.is_symlink()),
                    key=lambda p: p.relative_to(root).as_posix()):
        rel = f.relative_to(root).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        h.update(bytes.fromhex(sha256_file(f)))
        n += 1
    return n, h.hexdigest()


def build(template_path: Path):
    old = json.loads(template_path.read_text(encoding="utf-8"))
    old_sha = hashlib.sha256(template_path.read_bytes()).hexdigest()
    paths = []
    for item in old["paths"]:
        p = Path(item["abs"])
        out = dict(item)
        if p.is_file() and not p.is_symlink():
            out.update(kind="file", entries=None, sha256=sha256_file(p), dir_sha256=None)
        elif p.is_dir() and not p.is_symlink():
            n, d = tree_sha(p)
            out.update(kind="dir", entries=n, sha256=None, dir_sha256=d)
        else:
            out.update(kind="absent", entries=0, sha256=None, dir_sha256=None)
        # 运行期必写的公共目录只做“排除”，不做“全程不变”断言。
        abs_s = out.get("abs", "")
        out["invariant_required"] = not (
            out["kind"] == "absent"
            or "/.codebuddy/logs" in abs_s
            or "/.codebuddy/local_storage" in abs_s
        )
        paths.append(out)
    return {
        "schema": "math_exp.prereg.public_path_allowlist/3",
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "supersedes": {"path": template_path.name, "sha256": old_sha},
        "purpose": old.get("purpose"),
        "launcher": old.get("launcher"),
        "cli_version": old.get("cli_version"),
        "env_unset_list": old.get("env_unset_list"),
        "hash_algorithm": {
            "name": "sha256_tree_v1",
            "file": "sha256(file bytes)",
            "directory": "recursive regular files, ignore symlinks; sort by POSIX relative path (Unicode code point / UTF-8); for each: H.update(relpath UTF-8); H.update(b'\\x00'); H.update(sha256(file bytes).digest()); empty dir = sha256(b''); no other separators",
            "encoding": "UTF-8; POSIX '/' separators; no leading './' or '/'",
            "symlinks": "ignored",
            "absent": "null",
        },
        "generator": "allowlist_hash.py",
        "note": "v3 is script-generated from v2 path list; v1/v2 retained. Do not append/replace after batch starts.",
        "paths": paths,
    }



def build_file_manifest(data, allowlist_path: Path):
    """Per-file baseline for M3, generated from the same allowlist source.

    Only invariant_required=true paths are included.  Mutable public dirs are
    handled by the per-problem before/after trace, not by this baseline.
    """
    entries = []
    for item in data["paths"]:
        if not item.get("invariant_required", True):
            continue
        p = Path(item["abs"])
        base = {
            "path": item["path"],
            "abs": item["abs"],
            "invariant_required": True,
        }
        if item.get("kind") == "file":
            entries.append(dict(base, kind="file", rel=Path(item["abs"]).name,
                                sha256=sha256_file(p), size=p.stat().st_size))
        elif item.get("kind") == "dir":
            fs = sorted((x for x in p.rglob("*") if x.is_file() and not x.is_symlink()),
                        key=lambda x: x.relative_to(p).as_posix())
            if not fs:
                entries.append(dict(base, kind="dir", rel=".", files=0,
                                    sha256=None, size=None,
                                    dir_sha256=item.get("dir_sha256")))
            for f in fs:
                entries.append(dict(base, kind="file", rel=f.relative_to(p).as_posix(),
                                    sha256=sha256_file(f), size=f.stat().st_size))
        else:
            entries.append(dict(base, kind="absent", rel=".", sha256=None, size=None))
    return {
        "schema": "math_exp.prereg.public_path_file_manifest/1",
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_allowlist": allowlist_path.name,
        "source_allowlist_sha256": sha256_file(allowlist_path),
        "generator": "allowlist_hash.py",
        "generator_sha256": sha256_file(Path(__file__).resolve()),
        "coverage": "invariant_required=true only",
        "entries": entries,
    }

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="PUBLIC_PATH_ALLOWLIST_20261203.json")
    ap.add_argument("--out", default="PUBLIC_PATH_ALLOWLIST_20261203_v3.json")
    ap.add_argument("--check", action="store_true", help="verify invariant_required=true paths only")
    ap.add_argument("--check-all", action="store_true", help="verify every path, including mutable logs/local_storage")
    ap.add_argument("--file-manifest-out", default="", help="write M3 per-file baseline for invariant paths")
    ns = ap.parse_args(argv)
    data = build(Path(ns.input))
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if ns.file_manifest_out:
        fm = build_file_manifest(data, Path(ns.input))
        Path(ns.file_manifest_out).write_text(json.dumps(fm, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("wrote", ns.file_manifest_out, "sha256", hashlib.sha256(Path(ns.file_manifest_out).read_bytes()).hexdigest())
        return 0

    if ns.check or ns.check_all:
        # --check verifies only invariant_required=true paths; mutable runtime
        # dirs (logs/local_storage) are explicitly excluded from the freeze.
        old = json.loads(Path(ns.input).read_text(encoding="utf-8"))
        by_abs = {x["abs"]: x for x in data["paths"]}
        bad = []
        skipped = []
        for x in old["paths"]:
            if not ns.check_all and not x.get("invariant_required", True):
                skipped.append({"path": x["path"], "reason": "invariant_required=false"})
                continue
            y = by_abs[x["abs"]]
            if (x.get("dir_sha256") or x.get("sha256")) != (y.get("dir_sha256") or y.get("sha256")):
                bad.append({"path": x["path"], "old": x.get("dir_sha256") or x.get("sha256"), "new": y.get("dir_sha256") or y.get("sha256")})
        print(json.dumps({"ok": not bad, "mode": "all" if ns.check_all else "invariant", "mismatches": bad, "skipped_mutable": skipped}, ensure_ascii=False, indent=2))
        return 0 if not bad else 1
    Path(ns.out).write_text(text, encoding="utf-8")
    print("wrote", ns.out, "sha256", hashlib.sha256(Path(ns.out).read_bytes()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
