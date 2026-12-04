"""Execution-side JSONL -> EvalRecord loader (M4-HG-4).

v4.1 had ``pair_provenance.verify_pair_sha256`` but no production caller that
loaded evaluator records.  This module is the single execution-side loading
path: it joins the record file with the source-pair file by ``request_id`` and
verifies the pair hash *before* constructing ``EvalRecord``.

The audit-only fixture (``_audit_only`` / ``fixture=true``) is deliberately
rejected by default.  It is a structural fixture, not an eval input.
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import fields
from pathlib import Path
from typing import Any, Dict, List, Optional

from a2a_vec.m3.metrics import EvalRecord
from a2a_vec.m3.pair_provenance import PAIR_CONTENT_FIELDS, verify_pair_sha256

SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
RECORD_SCHEMA = "a2a_vec.eval_record/1"


class RecordLoadError(ValueError):
    """A malformed or provenance-invalid evaluation record."""

    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__("%s: %s" % (code, detail) if detail else code)


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        raise RecordLoadError("FILE_NOT_FOUND", str(path))
    rows: List[Dict[str, Any]] = []
    try:
        with path.open(encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                text = line.strip()
                if not text:
                    continue
                try:
                    obj = json.loads(text)
                except json.JSONDecodeError as exc:
                    raise RecordLoadError(
                        "JSON_INVALID", "%s:%d: %s" % (path, lineno, exc)
                    ) from exc
                if not isinstance(obj, dict):
                    raise RecordLoadError(
                        "JSON_NOT_OBJECT", "%s:%d" % (path, lineno)
                    )
                rows.append(obj)
    except OSError as exc:
        raise RecordLoadError("FILE_UNREADABLE", "%s: %s" % (path, exc)) from exc
    if not rows:
        raise RecordLoadError("FILE_EMPTY", str(path))
    return rows


def _index_unique(rows: List[Dict[str, Any]], kind: str) -> Dict[str, Dict[str, Any]]:
    index: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        request_id = row.get("request_id")
        if not isinstance(request_id, str) or not request_id.strip():
            raise RecordLoadError("REQUEST_ID_MISSING", kind)
        if request_id in index:
            raise RecordLoadError("DUPLICATE_REQUEST_ID", "%s:%s" % (kind, request_id))
        index[request_id] = row
    return index


def _require_pair_payload(pair: Dict[str, Any]) -> None:
    missing = [key for key in PAIR_CONTENT_FIELDS if key not in pair]
    if missing:
        raise RecordLoadError("PAIR_FIELDS_MISSING", ",".join(missing))


def _verify_pair(record: Dict[str, Any], pair: Dict[str, Any]) -> str:
    """Verify the record's expected hash and the pair's own declaration."""
    expected = record.get("pair_sha256")
    if not isinstance(expected, str) or not expected.strip():
        raise RecordLoadError("PAIR_SHA_MISSING", str(record.get("request_id", "")))
    if not SHA256_RE.match(expected.strip()):
        raise RecordLoadError("PAIR_SHA_FORMAT_INVALID", str(expected))
    declared = pair.get("pair_sha256")
    if declared is not None:
        if not isinstance(declared, str) or not SHA256_RE.match(declared.strip()):
            raise RecordLoadError("PAIR_SHA_FORMAT_INVALID", "pair:" + str(declared))
        if declared.strip().lower() != expected.strip().lower():
            raise RecordLoadError(
                "PAIR_SHA_DECLARATION_MISMATCH",
                "record=%s pair=%s" % (expected, declared),
            )
    _require_pair_payload(pair)
    # Raises ValueError with PAIR_SHA256_MISMATCH on content tampering.
    verify_pair_sha256(pair, expected.strip())
    return expected.strip()


def load_eval_records(records_path: str, pairs_path: str) -> List[EvalRecord]:
    """Load paired records; refuse fixture-only material and any hash mismatch."""
    records = _index_unique(_read_jsonl(Path(records_path)), "records")
    pairs = _index_unique(_read_jsonl(Path(pairs_path)), "pairs")

    missing = sorted(set(records) - set(pairs))
    extra = sorted(set(pairs) - set(records))
    if missing:
        raise RecordLoadError("PAIR_MISSING", ",".join(missing[:5]))
    if extra:
        raise RecordLoadError("PAIR_EXTRA", ",".join(extra[:5]))

    loaded: List[EvalRecord] = []
    allowed = {field.name for field in fields(EvalRecord)}
    for request_id in records:
        record = records[request_id]
        pair = pairs[request_id]

        if record.get("fixture") is True or pair.get("_audit_only") or pair.get("fixture") is True:
            raise RecordLoadError("FIXTURE_NOT_EVAL_INPUT", request_id)

        schema = record.get("record_schema")
        if schema is not None and schema != RECORD_SCHEMA:
            raise RecordLoadError("RECORD_SCHEMA_UNSUPPORTED", str(schema))

        for key in ("domain", "problem_class"):
            if record.get(key) != pair.get(key):
                raise RecordLoadError(
                    "PAIR_DIMENSION_MISMATCH",
                    "%s:%s" % (request_id, key),
                )

        _verify_pair(record, pair)

        kwargs = {key: value for key, value in record.items() if key in allowed}
        kwargs["request_id"] = request_id
        kwargs["pair_sha256"] = record["pair_sha256"].strip()
        loaded.append(EvalRecord(**kwargs))
    return loaded


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Load paired eval records with provenance checks")
    parser.add_argument("--records", required=True)
    parser.add_argument("--pairs", required=True)
    args = parser.parse_args(argv)
    try:
        loaded = load_eval_records(args.records, args.pairs)
    except (RecordLoadError, ValueError) as exc:
        print("[record_loader] REJECT %s" % exc)
        return 2
    print("[record_loader] loaded=%d" % len(loaded))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
