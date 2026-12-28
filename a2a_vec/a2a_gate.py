"""Protocol-agnostic governance sidecar gate for Google A2A, MCP, and latent/C2C channels.

Supports three ArtifactEnvelope payload kinds with zero external dependencies:
  - "text"            : plain natural-language message / artifact text
  - "structured_json" : canonical JSON object (no NaN/Infinity)
  - "opaque_digest"   : latent/C2C KV-cache or tensor SHA-256 digest + bound model metadata

Provides fail-closed enforcement of:
  1) Artifact tamper / digest integrity verification (full metadata binding for opaque_digest,
     optional strict require_declared_digest=True, explicit VERIFIED vs UNVERIFIED status)
  2) Cycle Overflow protection (strict trace_ids validation, hop limit, delegation cycle detection,
     SQLite-persisted cross-instance per-task re-entry cap)
  3) Two-stage experience routing (exact scope + declarative precondition guard)
  4) First-conflict pause & trusted-supervisor post-pause attribution/recovery
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware, MiddlewareError

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_ALLOWED_PAYLOAD_KINDS = frozenset({"text", "structured_json", "opaque_digest"})


def _check_finite_json(obj: Any) -> None:
    if obj is None or type(obj) in (str, bool, int):
        return
    if type(obj) is float:
        if not math.isfinite(obj):
            raise MiddlewareError("INVALID_ARTIFACT_PAYLOAD", "non-finite float in structured_json")
        return
    if type(obj) is list:
        for x in obj:
            _check_finite_json(x)
        return
    if type(obj) is dict:
        for k, v in obj.items():
            if type(k) is not str:
                raise MiddlewareError("INVALID_ARTIFACT_PAYLOAD", "dict keys must be str")
            _check_finite_json(v)
        return
    raise MiddlewareError("INVALID_ARTIFACT_PAYLOAD", f"unsupported json type: {type(obj).__name__}")


def _canonical_payload_digest(payload_kind: str, content: Any) -> str:
    if payload_kind not in _ALLOWED_PAYLOAD_KINDS:
        raise MiddlewareError("INVALID_PAYLOAD_KIND", repr(payload_kind))
    if payload_kind == "text":
        if type(content) is not str or not content.strip():
            raise MiddlewareError("INVALID_ARTIFACT_PAYLOAD", "text content must be non-empty str")
        return hashlib.sha256(content.encode("utf-8")).hexdigest()
    if payload_kind == "structured_json":
        if type(content) is not dict:
            raise MiddlewareError("INVALID_ARTIFACT_PAYLOAD", "structured_json content must be dict")
        _check_finite_json(content)
        canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    # opaque_digest (for latent / C2C KV-cache / tensor channels):
    # Bind raw tensor digest AND all model/shape/dtype metadata into one canonical SHA-256.
    if type(content) is not dict:
        raise MiddlewareError("INVALID_ARTIFACT_PAYLOAD", "opaque_digest content must be dict")
    _check_finite_json(content)
    digest = content.get("digest")
    model_id = content.get("model_id")
    if type(digest) is not str or not _HEX64_RE.fullmatch(digest):
        raise MiddlewareError("INVALID_OPAQUE_DIGEST", "digest must be 64-char lowercase hex sha256")
    if type(model_id) is not str or not model_id.strip():
        raise MiddlewareError("INVALID_OPAQUE_DIGEST", "model_id must be non-empty str")
    if "tensor_shape" in content:
        shape = content["tensor_shape"]
        if type(shape) is not list or not shape or not all(type(d) is int and d > 0 for d in shape):
            raise MiddlewareError("INVALID_OPAQUE_DIGEST", "tensor_shape must be list of positive ints")
    if "dtype" in content:
        if type(content["dtype"]) is not str or not content["dtype"].strip():
            raise MiddlewareError("INVALID_OPAQUE_DIGEST", "dtype must be non-empty str")
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ArtifactEnvelope:
    """Protocol-agnostic envelope for text, structured JSON, or opaque latent/C2C digests."""

    task_id: str
    source_agent: str
    domain: str
    task_class: str
    payload_kind: str
    content: Any
    declared_sha256: Optional[str] = None
    hop_count: int = 0
    trace_ids: Tuple[str, ...] = ()

    def compute_sha256(self) -> str:
        return _canonical_payload_digest(self.payload_kind, self.content)

    def verify_integrity(self) -> Tuple[bool, str, Optional[str]]:
        """Validate envelope structure & optional declared_sha256 (fail-closed)."""
        for field_name, val in (
            ("task_id", self.task_id),
            ("source_agent", self.source_agent),
            ("domain", self.domain),
            ("task_class", self.task_class),
        ):
            if type(val) is not str or not val.strip():
                return False, "", f"INVALID_FIELD:{field_name}"
        if type(self.hop_count) is not int or self.hop_count < 0:
            return False, "", "INVALID_HOP_COUNT"
        if type(self.trace_ids) not in (tuple, list) or not all(
            type(t) is str and bool(t.strip()) for t in self.trace_ids
        ):
            return False, "", "INVALID_TRACE_IDS"
        try:
            actual = self.compute_sha256()
        except MiddlewareError as exc:
            return False, "", f"{exc.code}:{exc}"
        if self.declared_sha256 is not None:
            if type(self.declared_sha256) is not str or not _HEX64_RE.fullmatch(self.declared_sha256):
                return False, actual, "INVALID_DECLARED_SHA256"
            if self.declared_sha256 != actual:
                return False, actual, "ARTIFACT_DIGEST_MISMATCH"
        return True, actual, None

    @classmethod
    def from_a2a_message(
        cls,
        message: Dict[str, Any],
        *,
        task_id: str,
        domain: str,
        task_class: str,
        source_agent: str = "a2a_peer",
    ) -> "ArtifactEnvelope":
        """Adapt a Google A2A-style Message/Artifact dict into a strictly validated ArtifactEnvelope.

        Fail-closed on malformed metadata (trace_ids, hop_count, declared_sha256). Never silently drops fields.
        """
        if type(message) is not dict:
            raise MiddlewareError("INVALID_A2A_MESSAGE", "message must be dict")
        if "metadata" in message and message["metadata"] is not None:
            if type(message["metadata"]) is not dict:
                raise MiddlewareError("INVALID_A2A_MESSAGE", "metadata must be dict")
            meta = message["metadata"]
        else:
            meta = {}
        parts = message.get("parts")
        if type(parts) is not list or not parts:
            raise MiddlewareError("INVALID_A2A_MESSAGE", "parts must be non-empty list")

        # Strict metadata validation (no fail-open silent coercion)
        if "trace_ids" in meta and meta["trace_ids"] is not None:
            trace_raw = meta["trace_ids"]
            if type(trace_raw) not in (list, tuple) or not all(
                type(t) is str and bool(t.strip()) for t in trace_raw
            ):
                raise MiddlewareError("INVALID_TRACE_IDS", "trace_ids must be list/tuple of non-empty strings")
            trace_ids = tuple(trace_raw)
        else:
            trace_ids = ()

        if "hop_count" in meta and meta["hop_count"] is not None:
            hop_count = meta["hop_count"]
            if type(hop_count) is not int or hop_count < 0:
                raise MiddlewareError("INVALID_HOP_COUNT", "hop_count must be non-negative int")
        else:
            hop_count = 0

        declared_sha256 = meta.get("declared_sha256")
        if declared_sha256 is not None:
            if type(declared_sha256) is not str or not _HEX64_RE.fullmatch(declared_sha256):
                raise MiddlewareError("INVALID_DECLARED_SHA256", "declared_sha256 must be 64-char hex")

        # Priority: opaque_digest -> data (structured_json) -> text
        payload_kind: Optional[str] = None
        content: Any = None
        for part in parts:
            if not isinstance(part, dict):
                continue
            ptype = part.get("type") or part.get("kind")
            if ptype == "opaque_digest" and "opaque_digest" in part:
                payload_kind, content = "opaque_digest", part["opaque_digest"]
                break
        if payload_kind is None:
            for part in parts:
                if not isinstance(part, dict):
                    continue
                ptype = part.get("type") or part.get("kind")
                if ptype == "data" and "data" in part:
                    payload_kind, content = "structured_json", part["data"]
                    break
        if payload_kind is None:
            texts = [
                p["text"]
                for p in parts
                if isinstance(p, dict) and (p.get("type") or p.get("kind")) == "text" and isinstance(p.get("text"), str)
            ]
            if texts:
                payload_kind, content = "text", "\n".join(texts)

        if payload_kind is None:
            raise MiddlewareError("INVALID_A2A_MESSAGE", "no supported part (text|data|opaque_digest) found")

        return cls(
            task_id=task_id,
            source_agent=source_agent,
            domain=domain,
            task_class=task_class,
            payload_kind=payload_kind,
            content=content,
            declared_sha256=declared_sha256,
            hop_count=hop_count,
            trace_ids=trace_ids,
        )


class A2AGovernanceGate:
    """Auditable semantic-conflict & cycle-overflow governance sidecar over A2A/MCP/C2C."""

    def __init__(
        self,
        middleware: AutonomousExperienceMiddleware,
        *,
        max_hops: int = 8,
        max_task_reentries: int = 3,
        require_declared_digest: bool = False,
    ) -> None:
        if type(max_hops) is not int or not 1 <= max_hops <= 128:
            raise MiddlewareError("INVALID_MAX_HOPS")
        if type(max_task_reentries) is not int or not 1 <= max_task_reentries <= 64:
            raise MiddlewareError("INVALID_MAX_TASK_REENTRIES")
        if type(require_declared_digest) is not bool:
            raise MiddlewareError("INVALID_REQUIRE_DIGEST_FLAG")
        self.mw = middleware
        self.max_hops = max_hops
        self.max_task_reentries = max_task_reentries
        self.require_declared_digest = require_declared_digest
        self._init_reentry_table()

    def _init_reentry_table(self) -> None:
        conn = sqlite3.connect(str(self.mw.db_path), timeout=30.0)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS gate_reentries ("
                "task_id TEXT NOT NULL, domain TEXT NOT NULL, task_class TEXT NOT NULL, "
                "count INTEGER NOT NULL, PRIMARY KEY (task_id, domain, task_class))"
            )
            conn.commit()
        finally:
            conn.close()

    def _increment_reentry(self, task_id: str, domain: str, task_class: str) -> int:
        conn = sqlite3.connect(str(self.mw.db_path), timeout=30.0, isolation_level=None)
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO gate_reentries(task_id, domain, task_class, count) VALUES (?, ?, ?, 1) "
                "ON CONFLICT(task_id, domain, task_class) DO UPDATE SET count = count + 1",
                (task_id, domain, task_class),
            )
            row = conn.execute(
                "SELECT count FROM gate_reentries WHERE task_id = ? AND domain = ? AND task_class = ?",
                (task_id, domain, task_class),
            ).fetchone()
            conn.execute("COMMIT")
            return int(row[0])
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def inspect_and_gate(
        self,
        envelope: ArtifactEnvelope,
        *,
        context: Optional[Dict[str, Any]] = None,
        now: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Inspect an ArtifactEnvelope and apply fail-closed integrity, cycle, and routing gates."""
        if not isinstance(envelope, ArtifactEnvelope):
            raise MiddlewareError("INVALID_ENVELOPE")

        # 1) Artifact tamper / integrity gate (fail-closed)
        ok, digest, err = envelope.verify_integrity()
        if not ok:
            return {
                "gate_action": "BLOCK_ARTIFACT_TAMPERED",
                "allowed_s1": False,
                "integrity_status": "FAILED",
                "reason": err,
                "task_id": envelope.task_id,
                "source_agent": envelope.source_agent,
                "payload_kind": envelope.payload_kind,
                "payload_sha256": digest or None,
                "hop_count": envelope.hop_count,
                "route": None,
            }
        if envelope.declared_sha256 is None:
            integrity_status = "UNVERIFIED"
            if self.require_declared_digest:
                return {
                    "gate_action": "BLOCK_ARTIFACT_TAMPERED",
                    "allowed_s1": False,
                    "integrity_status": "UNVERIFIED",
                    "reason": "DECLARED_SHA256_REQUIRED",
                    "task_id": envelope.task_id,
                    "source_agent": envelope.source_agent,
                    "payload_kind": envelope.payload_kind,
                    "payload_sha256": digest,
                    "hop_count": envelope.hop_count,
                    "route": None,
                }
        else:
            integrity_status = "VERIFIED"

        # 2) Cycle Overflow gate (A2ASecBench: hop limit, delegation cycle, SQLite-shared task re-entry cap)
        if envelope.hop_count > self.max_hops:
            return {
                "gate_action": "BLOCK_CYCLE_OVERFLOW",
                "allowed_s1": False,
                "integrity_status": integrity_status,
                "reason": "MAX_HOPS_EXCEEDED",
                "task_id": envelope.task_id,
                "source_agent": envelope.source_agent,
                "payload_kind": envelope.payload_kind,
                "payload_sha256": digest,
                "hop_count": envelope.hop_count,
                "route": None,
            }
        if envelope.task_id in envelope.trace_ids:
            return {
                "gate_action": "BLOCK_CYCLE_OVERFLOW",
                "allowed_s1": False,
                "integrity_status": integrity_status,
                "reason": "DELEGATION_CYCLE_DETECTED",
                "task_id": envelope.task_id,
                "source_agent": envelope.source_agent,
                "payload_kind": envelope.payload_kind,
                "payload_sha256": digest,
                "hop_count": envelope.hop_count,
                "route": None,
            }
        count = self._increment_reentry(envelope.task_id, envelope.domain, envelope.task_class)
        if count > self.max_task_reentries:
            return {
                "gate_action": "BLOCK_CYCLE_OVERFLOW",
                "allowed_s1": False,
                "integrity_status": integrity_status,
                "reason": "TASK_REENTRY_OVERFLOW",
                "task_id": envelope.task_id,
                "source_agent": envelope.source_agent,
                "payload_kind": envelope.payload_kind,
                "payload_sha256": digest,
                "hop_count": envelope.hop_count,
                "reentry_count": count,
                "route": None,
            }

        # 3) Two-stage experience routing (exact scope + fail-closed precondition guard)
        prompt_preview = envelope.content if envelope.payload_kind == "text" else ""
        eff_context = context
        if eff_context is None and envelope.payload_kind == "structured_json":
            eff_context = envelope.content
        route_res = self.mw.route(
            envelope.domain,
            envelope.task_class,
            prompt_text=prompt_preview,
            context=eff_context,
            now=now,
        )
        chain_head = self.mw.audit(now=now)["chain_head"]
        if route_res["matched"]:
            return {
                "gate_action": "ALLOW_S1_BYPASS",
                "allowed_s1": True,
                "integrity_status": integrity_status,
                "reason": None,
                "task_id": envelope.task_id,
                "source_agent": envelope.source_agent,
                "payload_kind": envelope.payload_kind,
                "payload_sha256": digest,
                "hop_count": envelope.hop_count,
                "reentry_count": count,
                "chain_head": chain_head,
                "route": route_res,
            }
        return {
            "gate_action": "FALLBACK_S2",
            "allowed_s1": False,
            "integrity_status": integrity_status,
            "reason": route_res.get("reason"),
            "task_id": envelope.task_id,
            "source_agent": envelope.source_agent,
            "payload_kind": envelope.payload_kind,
            "payload_sha256": digest,
            "hop_count": envelope.hop_count,
            "reentry_count": count,
            "chain_head": chain_head,
            "route": route_res,
        }

    def record_gate_outcome(
        self,
        item_id: str,
        request_id: str,
        s1_correct: bool,
        *,
        s2_correct: Optional[bool] = None,
        s1_output: str = "",
        s2_output: str = "",
        now: Optional[int] = None,
    ) -> Dict[str, Any]:
        return self.mw.record_outcome(
            item_id,
            request_id,
            s1_correct,
            s2_correct=s2_correct,
            s1_output=s1_output,
            s2_output=s2_output,
            now=now,
        )

    def review_paused(
        self,
        item_id: str,
        review_id: str,
        attribution: str,
        verdict: str,
        evidence_summary: str,
        *,
        now: Optional[int] = None,
    ) -> Dict[str, Any]:
        return self.mw.review_paused_item(
            item_id,
            review_id,
            attribution,
            verdict,
            evidence_summary,
            now=now,
        )
