"""Protocol-agnostic governance sidecar gate for Google A2A, MCP, and latent/C2C channels.

Supports three ArtifactEnvelope payload kinds with zero external dependencies:
  - "text"            : plain natural-language message / artifact text
  - "structured_json" : canonical JSON object (no NaN/Infinity)
  - "opaque_digest"   : latent/C2C KV-cache or tensor SHA-256 digest + model metadata

Provides fail-closed enforcement of:
  1) Artifact tamper / digest integrity verification (declared_sha256 vs computed_sha256)
  2) Cycle Overflow protection (hop limit, delegation cycle detection, per-task re-entry cap)
  3) Two-stage experience routing (exact scope + declarative precondition guard)
  4) First-conflict pause & trusted-supervisor post-pause attribution/recovery
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import threading
from dataclasses import dataclass
from typing import Any, Dict, Optional, Sequence, Tuple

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
    # opaque_digest (for latent / C2C KV-cache / tensor channels)
    if type(content) is not dict:
        raise MiddlewareError("INVALID_ARTIFACT_PAYLOAD", "opaque_digest content must be dict")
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
    return digest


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
        if type(self.trace_ids) not in (tuple, list) or not all(type(t) is str and t.strip() for t in self.trace_ids):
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
        """Adapt a Google A2A-style Message/Artifact dict into a verified ArtifactEnvelope.

        Supports A2A `parts` entries:
          - {"type": "data", "data": {...}}               -> structured_json
          - {"type": "opaque_digest", "opaque_digest": {}} -> opaque_digest (C2C / latent)
          - {"type": "text", "text": "..."}               -> text
        Optional metadata keys: `declared_sha256`, `hop_count`, `trace_ids`.
        """
        if type(message) is not dict:
            raise MiddlewareError("INVALID_A2A_MESSAGE", "message must be dict")
        meta = message.get("metadata") if isinstance(message.get("metadata"), dict) else {}
        parts = message.get("parts")
        if type(parts) is not list or not parts:
            raise MiddlewareError("INVALID_A2A_MESSAGE", "parts must be non-empty list")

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
            texts = [p["text"] for p in parts if isinstance(p, dict) and (p.get("type") or p.get("kind")) == "text" and isinstance(p.get("text"), str)]
            if texts:
                payload_kind, content = "text", "\n".join(texts)

        if payload_kind is None:
            raise MiddlewareError("INVALID_A2A_MESSAGE", "no supported part (text|data|opaque_digest) found")

        trace_raw = meta.get("trace_ids", ())
        trace_ids = tuple(trace_raw) if isinstance(trace_raw, (list, tuple)) else ()
        hop_count = meta.get("hop_count", 0)
        return cls(
            task_id=task_id,
            source_agent=source_agent,
            domain=domain,
            task_class=task_class,
            payload_kind=payload_kind,
            content=content,
            declared_sha256=meta.get("declared_sha256"),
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
    ) -> None:
        if type(max_hops) is not int or not 1 <= max_hops <= 128:
            raise MiddlewareError("INVALID_MAX_HOPS")
        if type(max_task_reentries) is not int or not 1 <= max_task_reentries <= 64:
            raise MiddlewareError("INVALID_MAX_TASK_REENTRIES")
        self.mw = middleware
        self.max_hops = max_hops
        self.max_task_reentries = max_task_reentries
        self._lock = threading.RLock()
        self._reentries: Dict[Tuple[str, str, str], int] = {}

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
                "reason": err,
                "task_id": envelope.task_id,
                "source_agent": envelope.source_agent,
                "payload_kind": envelope.payload_kind,
                "payload_sha256": digest or None,
                "hop_count": envelope.hop_count,
                "route": None,
            }

        # 2) Cycle Overflow gate (A2ASecBench: hop limit, delegation cycle, task re-entry cap)
        if envelope.hop_count > self.max_hops:
            return {
                "gate_action": "BLOCK_CYCLE_OVERFLOW",
                "allowed_s1": False,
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
                "reason": "DELEGATION_CYCLE_DETECTED",
                "task_id": envelope.task_id,
                "source_agent": envelope.source_agent,
                "payload_kind": envelope.payload_kind,
                "payload_sha256": digest,
                "hop_count": envelope.hop_count,
                "route": None,
            }
        reentry_key = (envelope.task_id, envelope.domain, envelope.task_class)
        with self._lock:
            count = self._reentries.get(reentry_key, 0) + 1
            self._reentries[reentry_key] = count
        if count > self.max_task_reentries:
            return {
                "gate_action": "BLOCK_CYCLE_OVERFLOW",
                "allowed_s1": False,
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
        # If structured_json and caller did not pass explicit context, use content directly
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
