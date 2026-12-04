#!/usr/bin/env python3
"""v4.1 append-only self-check: recompute all 80 pair_sha256 values.

Reads records/EVAL_RECORDS.jsonl and records/PAIRS_FIXTURE_80.jsonl from the
snapshot root. The fixture is audit-only; it is never an eval input.
Prints "<matches>/<records>" then the first five mismatches as JSON.
Exit code 0 only when all 80 records match.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def compute_pair_sha256(pair):
    payload = {k: pair[k] for k in ("question", "reference_answer", "domain", "problem_class")}
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_jsonl(path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        if obj.get("_schema"):
            continue
        rows.append(obj)
    return rows


def main():
    records = load_jsonl(ROOT / "records" / "EVAL_RECORDS.jsonl")
    fixtures = load_jsonl(ROOT / "records" / "PAIRS_FIXTURE_80.jsonl")
    by_id = {r["request_id"]: r for r in records}
    mismatches = []
    matched = 0
    seen = set()
    for item in fixtures:
        rid = item.get("request_id")
        seen.add(rid)
        record = by_id.get(rid)
        if record is None:
            mismatches.append({"request_id": rid, "reason": "NO_RECORD"})
            continue
        try:
            actual = compute_pair_sha256(item)
        except KeyError as exc:
            mismatches.append({"request_id": rid, "reason": "MISSING_FIELD:%s" % exc.args[0]})
            continue
        if item.get("pair_sha256") != actual or record.get("pair_sha256") != actual:
            mismatches.append({
                "request_id": rid,
                "recomputed": actual,
                "fixture": item.get("pair_sha256"),
                "record": record.get("pair_sha256"),
            })
        else:
            matched += 1
    for rid in by_id:
        if rid not in seen:
            mismatches.append({"request_id": rid, "reason": "NO_FIXTURE"})
    print("%d/%d" % (matched, len(records)))
    print(json.dumps(mismatches[:5], ensure_ascii=False))
    return 0 if matched == len(records) and len(fixtures) == len(records) and not mismatches else 1


if __name__ == "__main__":
    sys.exit(main())
