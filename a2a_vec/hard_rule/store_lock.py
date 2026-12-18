"""M4a T2-6 单写者存储原语（锁死基准 v1.0）。

实现依据（唯一）：

  - ``A2A-VEC/M4a_任务卡_20261204.md`` §4 B4（sha256 ``8701af3f…``）
  - ``A2A-VEC/M4a_覆盖矩阵_20261204.md`` 行 16 / 行 112–114
    （sha256 ``30091ab7…``）

B4 口径：

1. 单写者：lockfile + ``os.open(O_CREAT | O_EXCL)`` 原子创建；持有者写入 pid
   并 ``fsync``。第二个写入者拿不到锁即 ``WRITER_LOCK_HELD``。
2. 持久化：append-only JSONL；每条记录带 ``prev_sha256``，链头为 64 个 ``0``。
   写入后 ``fsync``；失败回滚到写入前长度并抛 ``FSYNC_FAILED``。
3. 链校验：重算每条 ``entry_sha256 = sha256(canonical(seq, prev, payload))``；
   任一 ``prev`` 断链、记录体被改、乱序、中间缺行均抛 ``CHAIN_HASH_MISMATCH``。
   若需检测整段尾部删除，调用方应在独立可信位置保存并传回 expected_head。
4. 可捕获的异常/中断路径用 ``try/finally`` 释放锁并删除 lockfile，不留僵尸锁。

固定错误码（不得改名）：

    WRITER_LOCK_HELD / CHAIN_HASH_MISMATCH / FSYNC_FAILED

本模块只使用标准库；不引入任何线程锁，也不把内存锁当作文件锁。
"""

from __future__ import annotations

import hashlib
from _thread import get_ident
import json
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .schema import HardRuleError, check_type

__all__ = [
    "ChainRecord",
    "GENESIS_SHA256",
    "LockedChainStore",
    "WriterLock",
    "canonical_json",
]

GENESIS_SHA256 = "0" * 64
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_RECORD_KEYS = frozenset({"seq", "prev_sha256", "payload", "entry_sha256"})


def _require_text(field_name: str, value: str) -> None:
    check_type(field_name, value, "str")
    if not value or value != value.strip():
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "%s must be a non-empty trimmed str" % field_name
        )


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def _invalid_number(token):
    raise ValueError("nonfinite number " + token)


def _nontext_key(value):
    if isinstance(value, dict):
        return any(type(k) is not str or _nontext_key(v) for k, v in value.items())
    return isinstance(value, (list, tuple)) and any(map(_nontext_key, value))


def _write(fd, data):
    view = memoryview(data)
    while view:
        n = os.write(fd, view)
        if not n:
            raise OSError("zero-byte write")
        view = view[n:]


def _ensure_parent(path: str) -> None:
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)


def _fsync(fd: int) -> None:
    """测试可替换的 fsync 边界；失败由调用方收敛为 ``FSYNC_FAILED``。"""
    os.fsync(fd)


# ---------------------------------------------------------------------------
# 文件锁
# ---------------------------------------------------------------------------
class WriterLock:
    """基于 O_CREAT|O_EXCL 的进程间单写者锁；支持 with 与显式 release。"""

    def __init__(self, lock_path: str) -> None:
        _require_text("lock_path", lock_path)
        self.lock_path = lock_path
        self._fd: Optional[int] = None
        self._owner = None

    def owned(self):
        if self._fd is None or self._owner != (os.getpid(), get_ident()):
            return False
        try:
            return os.path.samestat(os.fstat(self._fd), os.lstat(self.lock_path))
        except OSError:
            return False

    @property
    def held(self) -> bool:
        return self._fd is not None

    def acquire(self) -> "WriterLock":
        if self._fd is not None:
            raise HardRuleError(
                "WRITER_LOCK_HELD", "lock already held by this instance"
            )
        _ensure_parent(self.lock_path)
        try:
            fd = os.open(
                self.lock_path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o644,
            )
        except FileExistsError:
            raise HardRuleError(
                "WRITER_LOCK_HELD", "lockfile exists: %s" % self.lock_path
            ) from None
        except OSError as exc:
            raise HardRuleError(
                "WRITER_LOCK_HELD",
                "cannot create lockfile %s (%s)" % (self.lock_path, exc),
            ) from None

        try:
            _write(fd, ("%d\n" % os.getpid()).encode("ascii"))
            _fsync(fd)
        except OSError as exc:
            try:
                os.close(fd)
            finally:
                try:
                    os.unlink(self.lock_path)
                except OSError:
                    pass
            raise HardRuleError(
                "FSYNC_FAILED", "lockfile fsync failed: %s" % exc
            ) from None

        self._fd = fd
        self._owner = (os.getpid(), get_ident())
        return self

    def release(self) -> None:
        if self._fd is None:
            return
        if self._owner != (os.getpid(), get_ident()):
            raise HardRuleError("WRITER_LOCK_HELD", "release by non-owner")
        try:
            if self.owned():
                os.unlink(self.lock_path)
        finally:
            os.close(self._fd)
            self._fd = self._owner = None

    def __enter__(self) -> "WriterLock":
        return self.acquire()

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.release()
        return False


# ---------------------------------------------------------------------------
# 链记录
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ChainRecord:
    seq: int
    prev_sha256: str
    entry_sha256: str
    payload: Dict[str, Any]

    def __post_init__(self) -> None:
        check_type("ChainRecord.seq", self.seq, "int")
        if self.seq < 1:
            raise HardRuleError(
                "CHAIN_HASH_MISMATCH", "ChainRecord.seq must be >= 1"
            )
        for field_name in ("prev_sha256", "entry_sha256"):
            value = getattr(self, field_name)
            check_type("ChainRecord.%s" % field_name, value, "str")
            if _SHA256_RE.match(value) is None:
                raise HardRuleError(
                    "CHAIN_HASH_MISMATCH",
                    "ChainRecord.%s must be 64 lowercase hex chars" % field_name,
                )
        check_type("ChainRecord.payload", self.payload, "dict")
        object.__setattr__(self, "payload", dict(self.payload))

    def body(self) -> Dict[str, Any]:
        return {
            "seq": self.seq,
            "prev_sha256": self.prev_sha256,
            "payload": self.payload,
        }

    def as_dict(self) -> Dict[str, Any]:
        result = self.body()
        result["entry_sha256"] = self.entry_sha256
        return result


# ---------------------------------------------------------------------------
# 单写者链存储
# ---------------------------------------------------------------------------
class LockedChainStore:
    """append-only JSONL 哈希链；每次写持文件锁，写后 fsync。"""

    def __init__(self, jsonl_path: str, lock_path: Optional[str] = None) -> None:
        _require_text("jsonl_path", jsonl_path)
        if lock_path is None:
            lock_path = jsonl_path + ".lock"
        _require_text("lock_path", lock_path)
        self.jsonl_path = jsonl_path
        self.lock_path = lock_path
        self._writer = WriterLock(lock_path)

    def writer_lock(self) -> WriterLock:
        return self._writer

    # -- 读与校验 -----------------------------------------------------------
    def _read_records(self) -> Tuple[ChainRecord, ...]:
        if not os.path.isfile(self.jsonl_path):
            return ()
        records: List[ChainRecord] = []
        try:
            with open(self.jsonl_path, "r", encoding="utf-8") as handle:
                for line_number, line in enumerate(handle, start=1):
                    text = line.strip()
                    if not text:
                        continue
                    try:
                        obj = json.loads(text, object_pairs_hook=_unique, parse_constant=_invalid_number)
                    except ValueError as exc:
                        raise HardRuleError(
                            "CHAIN_HASH_MISMATCH",
                            "line %d is not JSON: %s" % (line_number, exc),
                        ) from None
                    records.append(self._to_record(obj, line_number))
        except (OSError, UnicodeError) as exc:
            raise HardRuleError(
                "CHAIN_HASH_MISMATCH", "cannot read chain: %s" % exc
            ) from None
        return tuple(records)

    @staticmethod
    def _to_record(obj: Any, line_number: int) -> ChainRecord:
        if type(obj) is not dict or set(obj.keys()) != _RECORD_KEYS:
            raise HardRuleError(
                "CHAIN_HASH_MISMATCH",
                "line %d record shape invalid" % line_number,
            )
        try:
            return ChainRecord(
                seq=obj["seq"],
                prev_sha256=obj["prev_sha256"],
                entry_sha256=obj["entry_sha256"],
                payload=obj["payload"],
            )
        except HardRuleError:
            raise
        except Exception as exc:
            raise HardRuleError(
                "CHAIN_HASH_MISMATCH",
                "line %d record invalid: %s" % (line_number, exc),
            ) from None

    @staticmethod
    def _verify_records(records: Tuple[ChainRecord, ...]) -> None:
        prev = GENESIS_SHA256
        for index, record in enumerate(records, start=1):
            if record.seq != index:
                raise HardRuleError(
                    "CHAIN_HASH_MISMATCH",
                    "seq discontinuity at %d: got %d" % (index, record.seq),
                )
            if record.prev_sha256 != prev:
                raise HardRuleError(
                    "CHAIN_HASH_MISMATCH",
                    "prev_sha256 broken at seq %d" % index,
                )
            expected = hashlib.sha256(
                canonical_json(record.body()).encode("utf-8")
            ).hexdigest()
            if expected != record.entry_sha256:
                raise HardRuleError(
                    "CHAIN_HASH_MISMATCH",
                    "entry_sha256 mismatch at seq %d" % index,
                )
            prev = expected

    def verify(self, *, expected_head=None) -> Tuple[ChainRecord, ...]:
        try:
            records = self._read_records()
            self._verify_records(records)
        except (ValueError, OverflowError) as exc:
            raise HardRuleError("CHAIN_HASH_MISMATCH", str(exc)) from exc
        head = records[-1].entry_sha256 if records else GENESIS_SHA256
        if expected_head is not None and head != expected_head:
            raise HardRuleError("CHAIN_HASH_MISMATCH", "head differs from trusted checkpoint")
        return records

    def records(self) -> Tuple[ChainRecord, ...]:
        return self.verify()

    def last(self) -> Optional[ChainRecord]:
        records = self.verify()
        return records[-1] if records else None

    # -- 写 -----------------------------------------------------------------
    def append(self, payload: Dict[str, Any]) -> ChainRecord:
        return self.append_many((payload,))[0]

    def append_many(self, payloads, *, expected_head=None):
        """Validate once under one writer lock, then append and sync a single batch."""
        with self.writer_lock():
            return self._batch(tuple(payloads), expected_head)

    def append_under_lock(self, payload: Dict[str, Any]) -> ChainRecord:
        return self._batch((payload,), None)[0]

    def _batch(self, payloads, expected_head):
        if not self._writer.owned():
            raise HardRuleError("WRITER_LOCK_HELD", "use this store's writer_lock()")
        history = self.verify(expected_head=expected_head)
        records = self.make_records(history, payloads)
        if records:
            if not self._writer.owned():
                raise HardRuleError("WRITER_LOCK_HELD", "writer lock lost")
            self._append_line("".join(canonical_json(r.as_dict()) + "\n" for r in records))
        return records

    @staticmethod
    def make_records(history, payloads):
        prev = history[-1].entry_sha256 if history else GENESIS_SHA256
        records = []
        for seq, payload in enumerate(payloads, len(history) + 1):
            try:
                if type(payload) is not dict:
                    raise TypeError("payload must be exactly dict")
                # Copy nested values, normalise tuples, reject ambiguous key coercions.
                raw = canonical_json(payload)
                data = json.loads(raw, object_pairs_hook=_unique)
                if _nontext_key(payload):
                    raise ValueError("payload keys must be strings")
                body = dict(seq=seq, prev_sha256=prev, payload=data)
                prev = hashlib.sha256(canonical_json(body).encode()).hexdigest()
                record = ChainRecord(entry_sha256=prev, **body)
            except (ValueError, TypeError, OverflowError, RecursionError) as exc:
                raise HardRuleError("SCHEMA_TYPE_MISMATCH", str(exc)) from exc
            records.append(record)
        return tuple(records)

    def _append_line(self, line: str) -> None:
        _ensure_parent(self.jsonl_path)
        try:
            fd = os.open(
                self.jsonl_path,
                os.O_CREAT | os.O_RDWR | os.O_APPEND,
                0o644,
            )
        except OSError as exc:
            raise HardRuleError(
                "FSYNC_FAILED", "cannot open chain for append: %s" % exc
            ) from None

        original_size = os.fstat(fd).st_size
        try:
            data = line.encode("utf-8")
            if original_size and os.pread(fd, 1, original_size - 1) != b"\n":
                data = b"\n" + data
            _write(fd, data)
            _fsync(fd)
        except OSError as exc:
            try:
                os.ftruncate(fd, original_size)
                _fsync(fd)
            except OSError:
                pass
            raise HardRuleError(
                "FSYNC_FAILED", "chain append/fsync failed: %s" % exc
            ) from None
        finally:
            os.close(fd)
