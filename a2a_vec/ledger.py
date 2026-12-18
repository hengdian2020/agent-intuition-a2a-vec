"""Single-writer, append-only E6/E7/E8 JSONL decision ledger."""

import hashlib
import json
import os
from .hard_rule.store_lock import LockedChainStore, _unique, _invalid_number, _nontext_key
from typing import Any, Dict, List, Optional

GENESIS_SHA256 = "0" * 64
_FIELDS = {"seq", "ts", "kind", "prev_sha256", "payload", "entry_sha256"}


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _digest(body: dict) -> str:
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()


class DecisionLedger:
    """The hash chain detects edits relative to a known head, not wholesale replacement."""

    def __init__(self, jsonl_path: Optional[str] = None) -> None:
        self.jsonl_path = jsonl_path
        self.entries: List[Dict[str, Any]] = self._read()
        self.seq = len(self.entries)
        self.prev_sha256 = self.entries[-1].get("entry_sha256") if self.entries else GENESIS_SHA256
        if not self._valid_chain():
            raise ValueError("invalid decision ledger hash chain")

    def _read(self):
        if not self.jsonl_path or not os.path.exists(self.jsonl_path):
            return []
        rows = []
        with open(self.jsonl_path, encoding="utf-8") as fh:
            for line in fh:
                row = json.loads(line, object_pairs_hook=_unique, parse_constant=_invalid_number)
                if not isinstance(row, dict) or not line.endswith("\n"):
                    raise ValueError("incomplete decision ledger record")
                rows.append(row)
        return rows

    def append(self, kind: str, payload: Dict[str, Any], ts: int) -> Dict[str, Any]:
        if type(ts) is not int or type(kind) is not str or not kind.strip() or type(payload) is not dict or _nontext_key(payload):
            raise ValueError("invalid decision event")
        body = dict(seq=self.seq + 1, ts=ts, kind=kind, prev_sha256=self.prev_sha256, payload=payload)
        digest = _digest(body)
        encoded = canonical_json(dict(body, entry_sha256=digest))
        # Disconnect the audit snapshot from the caller's mutable payload.
        record = json.loads(encoded)
        if self.jsonl_path:
            disk = LockedChainStore(os.fspath(self.jsonl_path))
            with disk.writer_lock():
                if not self._valid_chain() or canonical_json(self._read()) != canonical_json(self.entries):
                    raise ValueError("stale or damaged decision ledger")
                disk._append_line(encoded + "\n")
        self.entries.append(record)
        self.prev_sha256 = digest
        self.seq += 1
        return json.loads(encoded)

    def _valid_chain(self) -> bool:
        prev = GENESIS_SHA256
        for index, record in enumerate(self.entries, 1):
            if not isinstance(record, dict) or record.keys() != _FIELDS:
                return False
            if (type(record["seq"]) is not int or type(record["ts"]) is not int or
                    type(record["kind"]) is not str or not record["kind"].strip() or
                    type(record["payload"]) is not dict or record["seq"] != index or record["prev_sha256"] != prev):
                return False
            prev = _digest({k: v for k, v in record.items() if k != "entry_sha256"})
            if prev != record["entry_sha256"]:
                return False
        return self.seq == len(self.entries) and prev == self.prev_sha256

    def verify(self) -> bool:
        """Verify the entire in-memory chain and its persisted counterpart."""
        try:
            return self._valid_chain() and (not self.jsonl_path or canonical_json(self._read()) == canonical_json(self.entries))
        except (OSError, ValueError, TypeError):
            return False

    def by_kind(self, kind: str) -> List[Dict[str, Any]]:
        return [e for e in self.entries if e["kind"] == kind]

    def last(self, kind: Optional[str] = None) -> Optional[Dict[str, Any]]:
        return next((e for e in reversed(self.entries) if kind is None or e["kind"] == kind), None)
