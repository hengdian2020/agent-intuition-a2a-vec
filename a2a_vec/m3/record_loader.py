"""Single execution-side JSONL -> EvalRecord join, including provenance checks."""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import fields
from pathlib import Path
from typing import Any, Dict, List, Optional

from a2a_vec.m3.metrics import EvalRecord
from a2a_vec.m3.pair_provenance import (
    PAIR_CONTENT_FIELDS, SHA256_RE, compute_pair_sha256, verify_pair_sha256,
)

RECORD_SCHEMA = "a2a_vec.eval_record/1"
RECORD_FIELDS = frozenset(f.name for f in fields(EvalRecord))


class RecordLoadError(ValueError):
    """A malformed or provenance-invalid evaluation record."""

    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__("%s: %s" % (code, detail) if detail else code)


def _unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON field %r" % key)
        result[key] = value
    return result


def _finite_number(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("non-finite JSON number %r" % text)
    return value


def _read_index(path: Path, kind: str) -> Dict[str, Dict[str, Any]]:
    """Index directly, rejecting duplicate keys before JSON can overwrite them."""
    if not path.is_file():
        raise RecordLoadError("FILE_NOT_FOUND", str(path))
    index = {}
    try:
        with path.open(encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line, object_pairs_hook=_unique_object,
                                     parse_constant=_finite_number, parse_float=_finite_number)
                except ValueError as exc:
                    raise RecordLoadError("JSON_INVALID", "%s:%d: %s" % (path, lineno, exc)) from exc
                if not isinstance(obj, dict):
                    raise RecordLoadError("JSON_NOT_OBJECT", "%s:%d" % (path, lineno))
                rid = obj.get("request_id")
                if not isinstance(rid, str) or not rid.strip():
                    raise RecordLoadError("REQUEST_ID_MISSING", kind)
                if rid in index:
                    raise RecordLoadError("DUPLICATE_REQUEST_ID", "%s:%s" % (kind, rid))
                index[rid] = obj
    except (OSError, UnicodeError) as exc:
        raise RecordLoadError("FILE_UNREADABLE", "%s: %s" % (path, exc)) from exc
    if not index:
        raise RecordLoadError("FILE_EMPTY", str(path))
    return index


def read_joined(records_path, pairs_path, *, raw=False):
    """Validate both sources *before* any projection can drop audit flags."""
    records = _read_index(Path(records_path), "source" if raw else "records")
    pairs = _read_index(Path(pairs_path), "pairs")
    for code, diff in (("PAIR_MISSING", records.keys() - pairs.keys()),
                       ("PAIR_EXTRA", pairs.keys() - records.keys())):
        if diff:
            raise RecordLoadError(code, ",".join(sorted(diff)[:5]))

    for rid in sorted(records) if raw else records:
        record, pair = records[rid], pairs[rid]
        for item in (record, pair):
            if item.get("_audit_only") or item.get("fixture", False) is not False:
                raise RecordLoadError("FIXTURE_NOT_EVAL_INPUT", rid)
            if type(item.get("synthetic", False)) is not bool:
                raise RecordLoadError("SYNTHETIC_NOT_BOOL", rid)
        if record.get("record_schema", RECORD_SCHEMA) != RECORD_SCHEMA:
            raise RecordLoadError("RECORD_SCHEMA_UNSUPPORTED", str(record["record_schema"]))
        if "mode" not in record:
            raise RecordLoadError("NO_SOURCE_MODE", rid)
        missing = [key for key in PAIR_CONTENT_FIELDS if key not in pair]
        if missing:
            raise RecordLoadError("PAIR_FIELDS_MISSING", "%s:%s" % (rid, ",".join(missing)))
        for key in ("domain", "problem_class"):
            if raw:
                record.setdefault(key, pair[key])
            # JSON values True and 1 compare equal in Python, but their hashes differ.
            if json.dumps(record.get(key), sort_keys=True) != json.dumps(pair[key], sort_keys=True):
                raise RecordLoadError("PAIR_DIMENSION_MISMATCH", "%s:%s" % (rid, key))
        if not raw and not record.get("pair_sha256"):
            raise RecordLoadError("PAIR_SHA_MISSING", rid)
        hashes = set()
        for item in (pair, record):
            if "pair_sha256" in item:
                sha = item["pair_sha256"]
                if not isinstance(sha, str) or not SHA256_RE.fullmatch(sha.strip()):
                    raise RecordLoadError("PAIR_SHA_FORMAT_INVALID", rid)
                hashes.add(sha.strip().lower())
        if len(hashes) > 1:
            raise RecordLoadError("PAIR_SHA_DECLARATION_MISMATCH", rid)
        if raw:
            actual = compute_pair_sha256(pair)
            if hashes and actual not in hashes:
                raise RecordLoadError("PAIR_SHA_DECLARATION_MISMATCH", rid)
        else:
            actual = hashes.pop()
            verify_pair_sha256(pair, actual)
        record["pair_sha256"] = actual
        record["synthetic"] = record.get("synthetic", False) or pair.get("synthetic", False)
        yield record, pair


def load_eval_records(records_path: str, pairs_path: str) -> List[EvalRecord]:
    """A missing measurement stays unknown, even on an exploit-eligible arm."""
    loaded = []
    for record, _ in read_joined(records_path, pairs_path):
        kwargs = {k: v for k, v in record.items() if k in RECORD_FIELDS}
        kwargs.setdefault("bypass", None)
        loaded.append(EvalRecord(**kwargs))
    return loaded


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Load paired eval records with provenance checks")
    parser.add_argument("--records", required=True)
    parser.add_argument("--pairs", required=True)
    args = parser.parse_args(argv)
    try:
        loaded = load_eval_records(args.records, args.pairs)
    except ValueError as exc:
        print("[record_loader] REJECT %s" % exc)
        return 2
    print("[record_loader] loaded=%d" % len(loaded))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
