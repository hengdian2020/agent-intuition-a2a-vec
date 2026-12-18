"""Execution-side pair provenance for C2/R-A.

The evaluator computes ``pair_sha256`` when it loads a problem pair and
constructs an ``EvalRecord``.  Metrics only consume the field; they never
recompute it (a post-hoc recomputation would be self-certification).

Canonical rule (must be repeated verbatim in the C2 receipt):
UTF-8, ``json.dumps(payload, sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`` over only the four source fields:
question, reference_answer, domain, problem_class.
"""

import hashlib
import json
import re
from typing import Any, Dict

SHA256_RE = re.compile(r"[0-9a-fA-F]{64}")
PAIR_CONTENT_FIELDS = ("question", "reference_answer", "domain", "problem_class")


def canonical_pair_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("pair payload must be an object")
    missing = [key for key in PAIR_CONTENT_FIELDS if key not in payload]
    if missing:
        raise ValueError("pair payload missing fields: %s" % ",".join(missing))
    for key in PAIR_CONTENT_FIELDS:
        value = payload[key]
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ValueError("PAIR_FIELD_EMPTY: %s" % key)
    return {key: payload[key] for key in PAIR_CONTENT_FIELDS}


def canonical_pair_json(payload: Dict[str, Any]) -> str:
    return json.dumps(
        canonical_pair_payload(payload),
        sort_keys=True,
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def compute_pair_sha256(payload: Dict[str, Any]) -> str:
    """Compute the source-pair hash; call only on the execution side."""
    return hashlib.sha256(canonical_pair_json(payload).encode("utf-8")).hexdigest()


def verify_pair_sha256(payload: Dict[str, Any], expected: str) -> bool:
    """Raise ``ValueError`` when a source pair no longer matches its record."""
    actual = compute_pair_sha256(payload)
    if not isinstance(expected, str) or actual.lower() != expected.lower():
        raise ValueError(
            "PAIR_SHA256_MISMATCH: expected=%s actual=%s" % (expected, actual)
        )
    return True
