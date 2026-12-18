"""SQLite transaction backend with exactly the same canonical records as JSONL."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from .hard_rule.store_lock import (LockedChainStore, GENESIS_SHA256, canonical_json,
                                  _unique, _invalid_number, HardRuleError)


class SQLiteChainStore:
    """Cooperating writers use a single immediate transaction, including verification."""
    def __init__(self, path):
        self.path = Path(path)
        if str(self.path) == ":memory:":
            raise ValueError("persistent path required")
        self.path.parent.mkdir(exist_ok=True, parents=True)
        with closing(self._connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, body TEXT NOT NULL)")

    def _connect(self):
        db = sqlite3.connect(str(self.path), timeout=2)
        db.execute("PRAGMA synchronous=FULL")
        return db

    @staticmethod
    def _read(db, expected_head):
        rows = []
        for i, (seq, body) in enumerate(db.execute("SELECT seq,body FROM events ORDER BY seq"), 1):
            if seq != i or type(body) is not str:
                raise HardRuleError("CHAIN_HASH_MISMATCH", "invalid SQL row")
            obj = json.loads(body, object_pairs_hook=_unique, parse_constant=_invalid_number)
            rows.append(LockedChainStore._to_record(obj, i))
        records = tuple(rows)
        LockedChainStore._verify_records(records)
        head = records[-1].entry_sha256 if records else GENESIS_SHA256
        if expected_head is not None and expected_head != head:
            raise HardRuleError("CHAIN_HASH_MISMATCH", "unexpected head")
        return records

    def verify(self, *, expected_head=None):
        with closing(self._connect()) as db:
            return self._read(db, expected_head)

    def append(self, payload):
        return self.append_many((payload,))[0]

    def append_many(self, payloads, *, expected_head=None):
        data = tuple(payloads)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            history = self._read(db, expected_head)
            rows = LockedChainStore.make_records(history, data)
            db.executemany("INSERT INTO events VALUES(?,?)",
                           ((r.seq, canonical_json(r.as_dict())) for r in rows))
            return rows


def open_store(path):
    if Path(path).suffix in (".db", ".sqlite", ".sqlite3"):
        return SQLiteChainStore(path)
    if Path(path).suffix == ".jsonl":
        return LockedChainStore(str(path))
    raise ValueError("use .sqlite, .db or .jsonl")
