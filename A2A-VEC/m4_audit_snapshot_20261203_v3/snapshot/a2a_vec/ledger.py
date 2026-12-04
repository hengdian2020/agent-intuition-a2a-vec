"""Append-only hash-chained decision ledger (M1b · 台账全分量留证).

Every E6 / E7 / E8 decision writes one entry carrying its full component
set plus ``formula_version`` so that a later policy change (e.g. M4 alpha
re-calibration) can be replayed against historical decisions.

The chain is ``entry_sha256 = sha256(canonical(body))`` where ``body``
includes ``prev_sha256``, making silent edits detectable without a database.
"""

import hashlib
import json
import os
from typing import Any, Dict, List, Optional

GENESIS_SHA256 = "0" * 64


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class DecisionLedger:
    """Hash-chained, append-only decision ledger (pure stdlib, deterministic)."""

    def __init__(self, jsonl_path: Optional[str] = None) -> None:
        self.jsonl_path = jsonl_path
        self.entries: List[Dict[str, Any]] = []
        self.prev_sha256 = GENESIS_SHA256
        self.seq = 0

    def append(self, kind: str, payload: Dict[str, Any], ts: int) -> Dict[str, Any]:
        self.seq += 1
        body = {
            "seq": self.seq,
            "ts": ts,
            "kind": kind,
            "prev_sha256": self.prev_sha256,
            "payload": payload,
        }
        entry_sha256 = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
        record = dict(body)
        record["entry_sha256"] = entry_sha256
        self.entries.append(record)
        self.prev_sha256 = entry_sha256

        if self.jsonl_path:
            directory = os.path.dirname(self.jsonl_path)
            if directory:
                os.makedirs(directory, exist_ok=True)
            with open(self.jsonl_path, "a", encoding="utf-8") as fh:
                fh.write(canonical_json(record) + "\n")
        return record

    def verify(self) -> bool:
        """Recompute the whole chain; any edit/insert/reorder returns False."""
        prev = GENESIS_SHA256
        for index, record in enumerate(self.entries, start=1):
            if record.get("seq") != index:
                return False
            if record.get("prev_sha256") != prev:
                return False
            body = {
                "seq": record["seq"],
                "ts": record["ts"],
                "kind": record["kind"],
                "prev_sha256": record["prev_sha256"],
                "payload": record["payload"],
            }
            expected = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
            if expected != record.get("entry_sha256"):
                return False
            prev = expected
        return True

    def by_kind(self, kind: str) -> List[Dict[str, Any]]:
        return [e for e in self.entries if e["kind"] == kind]

    def last(self, kind: Optional[str] = None) -> Optional[Dict[str, Any]]:
        if kind is None:
            return self.entries[-1] if self.entries else None
        for entry in reversed(self.entries):
            if entry["kind"] == kind:
                return entry
        return None