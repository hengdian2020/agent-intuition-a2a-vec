#!/usr/bin/env python3
"""Generic three-way pair reconciliation for M4-HG-5.

Checks, per request_id:
  self-declared pair_sha256 == independently recomputed == EVAL_RECORDS pair_sha256

The canonical rule is explicit and parameterized.  The fixture is an audit
input only; this script does not authorize it as an eval input.

Exit codes:
  0  every record matched, no structural problem
  1  reconciliation mismatch (missing field, missing/extra/duplicate pair,
     invalid sha, hash mismatch); at most five are printed
  2  usage or structural input error (missing file, malformed JSON, duplicate
     request_id)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

DEFAULT_FIELDS = ("question", "reference_answer", "domain", "problem_class")
RULE = "json-sort-keys-utf8-v1"
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


class ReconError(Exception):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__("%s: %s" % (code, detail) if detail else code)


def compute_pair_sha256(pair: Dict[str, Any], fields: Sequence[str] = DEFAULT_FIELDS) -> str:
    payload = {key: pair[key] for key in fields}
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        raise ReconError("FILE_NOT_FOUND", str(path))
    rows: List[Dict[str, Any]] = []
    with path.open(encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            text = line.strip()
            if not text:
                continue
            try:
                obj = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ReconError("JSON_INVALID", "%s:%d: %s" % (path, lineno, exc)) from exc
            if not isinstance(obj, dict):
                raise ReconError("JSON_NOT_OBJECT", "%s:%d" % (path, lineno))
            if obj.get("_schema"):
                continue
            rows.append(obj)
    if not rows:
        raise ReconError("FILE_EMPTY", str(path))
    return rows


def index_unique(rows: List[Dict[str, Any]], label: str) -> Dict[str, Dict[str, Any]]:
    index: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        rid = row.get("request_id")
        if not isinstance(rid, str) or not rid.strip():
            raise ReconError("REQUEST_ID_MISSING", label)
        if rid in index:
            raise ReconError("DUPLICATE_REQUEST_ID", "%s:%s" % (label, rid))
        index[rid] = row
    return index


def validate_sha(value: Any) -> bool:
    return isinstance(value, str) and bool(SHA256_RE.match(value.strip()))


def reconcile(
    records_path: Path,
    pairs_path: Path,
    fields: Sequence[str] = DEFAULT_FIELDS,
    max_mismatches: int = 5,
) -> Tuple[int, int, List[Dict[str, Any]]]:
    records = index_unique(load_jsonl(records_path), "records")
    pairs = index_unique(load_jsonl(pairs_path), "pairs")

    mismatches: List[Dict[str, Any]] = []
    matched = 0
    for rid, record in records.items():
        item = pairs.get(rid)
        if item is None:
            mismatches.append({"request_id": rid, "reason": "NO_PAIR"})
            continue
        missing = [key for key in fields if key not in item]
        if missing:
            mismatches.append({"request_id": rid, "reason": "MISSING_FIELD:%s" % missing[0]})
            continue
        try:
            actual = compute_pair_sha256(item, fields)
        except Exception as exc:  # noqa: BLE001 - report the concrete field failure
            mismatches.append({"request_id": rid, "reason": "RECOMPUTE_ERROR:%s" % exc})
            continue
        declared_pair = item.get("pair_sha256")
        declared_record = record.get("pair_sha256")
        if not validate_sha(declared_pair) or not validate_sha(declared_record):
            mismatches.append({
                "request_id": rid,
                "reason": "SHA_FORMAT_INVALID",
                "pair": declared_pair,
                "record": declared_record,
                "recomputed": actual,
            })
            continue
        if declared_pair.strip().lower() != actual or declared_record.strip().lower() != actual:
            mismatches.append({
                "request_id": rid,
                "recomputed": actual,
                "pair": declared_pair,
                "record": declared_record,
            })
            continue
        matched += 1

    for rid in pairs:
        if rid not in records:
            mismatches.append({"request_id": rid, "reason": "EXTRA_PAIR"})

    return matched, len(records), mismatches[:max_mismatches]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="M4-HG-5 three-way pair reconciliation")
    parser.add_argument("--records", required=True, help="EVAL_RECORDS.jsonl")
    parser.add_argument("--pairs", required=True, help="source pair JSONL")
    parser.add_argument(
        "--rule",
        default=RULE,
        choices=(RULE,),
        help="canonicalization rule (default: %s)" % RULE,
    )
    parser.add_argument(
        "--fields",
        default=",".join(DEFAULT_FIELDS),
        help="comma-separated content fields (default: %s)" % ",".join(DEFAULT_FIELDS),
    )
    parser.add_argument("--max-mismatches", type=int, default=5)
    args = parser.parse_args(argv)
    fields = tuple(x.strip() for x in args.fields.split(",") if x.strip())
    if not fields:
        print("[pair_recon] usage: --fields must not be empty", file=sys.stderr)
        return 2
    try:
        matched, total, mismatches = reconcile(
            Path(args.records), Path(args.pairs), fields, max(1, args.max_mismatches)
        )
    except ReconError as exc:
        print("[pair_recon] %s" % exc, file=sys.stderr)
        return 2
    print("%d/%d" % (matched, total))
    print(json.dumps(mismatches, ensure_ascii=False))
    return 0 if matched == total and not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
