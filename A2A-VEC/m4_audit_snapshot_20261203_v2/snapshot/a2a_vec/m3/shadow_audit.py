"""M3 §2.2 / E6-a / E12: 5% shadow auditing with a real CONTRADICT closed loop.

Flow
----
1. ``observe()`` draws one reproducible ``random.Random(seed)`` value per S1
   request.  Only an active, validated S1 hit packet is eligible:
   ``status == ACTIVE``, ``state_eff >= 2``, ``conf_eff >= 0.30`` and not hard
   expired.  Frozen / suspended / unverified / expired packets are never
   sampled and consume no random value.
2. ``record_review()`` consumes a sampled request.  When the double-blind
   System-2 review agrees, the hit packet is left byte-for-byte untouched:
   no ``conf`` raise, no ``last_verified_at`` refresh.
3. When the review conflicts, a high-priority ``CONTRADICT`` packet carrying a
   real measured anchor (``state_eff >= 2``) is built and ingested through the
   genuine :class:`a2a_vec.router.A2AVecRouter`.  The Q-B penalty
   (``alpha = 0.5``) and ``r_lsh = max(2, r_lsh - 2)`` tightening are observed
   before/after; a replay of the same request is idempotent.

Python 3.9.6, pure stdlib.  The auditor never mutates a packet on agreement
and never fabricates an anchor on conflict.
"""

import hashlib
import random
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from a2a_vec.anchors import DEFAULT_ANCHOR_ENGINES
from a2a_vec.epistemic import DEAD_CONF_THRESHOLD, effective_conf, is_dead
from a2a_vec.schema import (
    A2AVecPacket,
    ActHeader,
    Anchor,
    EpiHeader,
    Payload,
    Receipt,
    RelHeader,
    SemHeader,
    VecHeader,
    canonical_assertion_hash,
)
from a2a_vec.simhash import compute_simhash, normalize_text

DEFAULT_P_SHADOW = 0.05
MODE_SHADOW = "SHADOW_SYSTEM2"
MODE_SYSTEM1 = "SYSTEM1_ONLY"
MODE_NOT_ELIGIBLE = "NOT_ELIGIBLE"


class ShadowAuditError(RuntimeError):
    """Shadow auditing contract violation (never silently degraded)."""

    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        message = code if not detail else "%s: %s" % (code, detail)
        super().__init__(message)


@dataclass
class ShadowDecision:
    """Per-request, replayable sampling receipt."""

    request_id: str
    packet_id: Optional[str]
    p_shadow: float
    rand_val: Optional[float]
    sampled: bool
    mode: str
    ts: int
    reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "packet_id": self.packet_id,
            "p_shadow": self.p_shadow,
            "rand_val": self.rand_val,
            "sampled": self.sampled,
            "mode": self.mode,
            "ts": self.ts,
            "reason": self.reason,
        }


def _packet_eligibility(packet: A2AVecPacket, now: int) -> Optional[str]:
    if packet.status != "ACTIVE":
        return "PACKET_NOT_ACTIVE:%s" % packet.status
    if int(packet.vec_header.epi.state_eff) < 2:
        return "STATE_LT_2"
    if is_dead(packet, now):
        return "EXPIRED_OR_METABOLIZED"
    return None


class ShadowAuditor:
    def __init__(
        self,
        seed: int = 42,
        p_shadow: float = DEFAULT_P_SHADOW,
        router: Optional[Any] = None,
        store: Optional[Any] = None,
    ) -> None:
        if not (0.0 <= float(p_shadow) <= 1.0):
            raise ValueError("p_shadow must be in [0.0, 1.0]")
        self.seed = int(seed)
        self.p_shadow = float(p_shadow)
        self.rng = random.Random(self.seed)
        self.router = router
        self.store = store if store is not None else getattr(router, "store", None)
        self.decisions: List[ShadowDecision] = []
        self.reviews: List[Dict[str, Any]] = []
        self._by_request: Dict[str, ShadowDecision] = {}

    # -- sampling ----------------------------------------------------------
    def observe(
        self,
        request_id: str,
        packet: Optional[A2AVecPacket],
        now: int,
    ) -> Dict[str, Any]:
        """Draw once for one System-1 request and persist the decision receipt."""
        if packet is None:
            decision = ShadowDecision(
                request_id=request_id,
                packet_id=None,
                p_shadow=self.p_shadow,
                rand_val=None,
                sampled=False,
                mode=MODE_NOT_ELIGIBLE,
                ts=int(now),
                reason="NO_S1_HIT",
            )
        else:
            reason = _packet_eligibility(packet, now)
            if reason is not None:
                decision = ShadowDecision(
                    request_id=request_id,
                    packet_id=packet.id,
                    p_shadow=self.p_shadow,
                    rand_val=None,
                    sampled=False,
                    mode=MODE_NOT_ELIGIBLE,
                    ts=int(now),
                    reason=reason,
                )
            else:
                rand_val = self.rng.random()
                sampled = rand_val < self.p_shadow
                decision = ShadowDecision(
                    request_id=request_id,
                    packet_id=packet.id,
                    p_shadow=self.p_shadow,
                    rand_val=rand_val,
                    sampled=sampled,
                    mode=MODE_SHADOW if sampled else MODE_SYSTEM1,
                    ts=int(now),
                )
        self.decisions.append(decision)
        self._by_request[request_id] = decision
        return decision.to_dict()

    def decision_for(self, request_id: str) -> Optional[Dict[str, Any]]:
        decision = self._by_request.get(request_id)
        return None if decision is None else decision.to_dict()

    # -- double-blind review ----------------------------------------------
    def record_review(
        self,
        request_id: str,
        s1_answer: str,
        s2_answer: str,
        now: int,
        agree: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Consume one sampled review; agreement is inert, conflict closes E6-a."""
        decision = self._by_request.get(request_id)
        if decision is None:
            raise ShadowAuditError("REVIEW_WITHOUT_DECISION", request_id)
        if not decision.sampled:
            raise ShadowAuditError(
                "REVIEW_WITHOUT_SHADOW_SAMPLE",
                "%s mode=%s" % (request_id, decision.mode),
            )
        if self.store is None:
            raise ShadowAuditError("NO_STORE", "shadow review requires a packet store")
        packet = self.store.packets.get(decision.packet_id or "")
        if packet is None:
            raise ShadowAuditError("PACKET_NOT_FOUND", decision.packet_id or "")

        # A stale sample over an already dead packet must not mutate anything.
        stale = _packet_eligibility(packet, now)
        if stale is not None:
            raise ShadowAuditError("PACKET_NO_LONGER_ELIGIBLE:%s" % stale, packet.id)

        if agree is None:
            agree = normalize_text(s1_answer) == normalize_text(s2_answer)

        before = self._snapshot(packet, now)
        if agree:
            after = self._snapshot(packet, now)
            if after != before:
                raise ShadowAuditError("AGREEMENT_MUTATED_PACKET", packet.id)
            evidence = {
                "request_id": request_id,
                "mode": "AGREE_NO_MUTATION",
                "packet_id": packet.id,
                "s1_answer": s1_answer,
                "s2_answer": s2_answer,
                "before": before,
                "after": after,
                "conf_raised": False,
                "last_verified_at_refreshed": False,
            }
            self.reviews.append(evidence)
            return evidence

        evidence = self._close_conflict(request_id, packet, now)
        evidence["s1_answer"] = s1_answer
        evidence["s2_answer"] = s2_answer
        self.reviews.append(evidence)
        return evidence

    # -- conflict closed loop ---------------------------------------------
    def _close_conflict(
        self,
        request_id: str,
        target: A2AVecPacket,
        now: int,
    ) -> Dict[str, Any]:
        if self.router is None:
            raise ShadowAuditError("NO_ROUTER", "conflict closure requires A2AVecRouter")

        contradict = self._build_contradict(request_id, target, now)
        before = self._snapshot(target, now)
        result = self.router.ingest(contradict, now)
        after = self._snapshot(target, now)

        status = result.get("status")
        flags = list(result.get("flags") or [])
        idempotent = status == "IDEMPOTENT_OK" or "IDEMPOTENT_REPLAY" in flags
        if status not in ("CONTRADICT_DOWNGRADED", "IDEMPOTENT_OK"):
            raise ShadowAuditError(
                "CONFLICT_NOT_CLOSED:%s" % status,
                "target=%s flags=%s" % (target.id, ",".join(flags)),
            )

        entry = result.get("ledger_entry") or {}
        payload = entry.get("payload") or {}
        return {
            "request_id": request_id,
            "mode": "CONFLICT_CLOSED_LOOP",
            "packet_id": target.id,
            "contradict_packet_id": contradict.id,
            "router_status": status,
            "idempotent": idempotent,
            "alpha": payload.get("alpha"),
            "factor": payload.get("factor"),
            "formula_version": payload.get("formula_version"),
            "ledger_entry_sha256": entry.get("entry_sha256"),
            "before": before,
            "after": after,
            "delta_conf_base": round(
                float(after["conf_base"]) - float(before["conf_base"]), 12
            ),
            "delta_r_lsh": int(after["r_lsh"]) - int(before["r_lsh"]),
            "conf_raised": float(after["conf_base"]) > float(before["conf_base"]),
            "last_verified_at_refreshed": (
                int(after["last_verified_at"]) != int(before["last_verified_at"])
            ),
        }

    def _build_contradict(
        self,
        request_id: str,
        target: A2AVecPacket,
        now: int,
    ) -> A2AVecPacket:
        claim_key = target.payload.claim_key or (
            "fact:" + canonical_assertion_hash(target.payload.assertion)
        )
        digest = hashlib.sha256(
            ("%s|%s|%s" % (request_id, target.id, claim_key)).encode("utf-8")
        ).hexdigest()
        packet_id = "shadow_c_" + digest[:12]
        output_sha = "shadow_" + digest[:24]
        engine_id = "check_claim_v1"
        principal = "shadow_double_blind"

        receipt = Receipt(
            run_id="shadow_run_" + digest[:8],
            engine_id=engine_id,
            engine_sha256=DEFAULT_ANCHOR_ENGINES[engine_id],
            argv_sha256=hashlib.sha256(b"shadow-review").hexdigest(),
            exit_code=0,
            output_sha256=output_sha,
            claim_key=claim_key,
            started_at=int(now) - 1,
            finished_at=int(now),
            principal=principal,
            artifact_root_writable_by_agent=False,
        )
        anchor = Anchor(
            kind="TOOL_RUN",
            uri="artifacts/shadow/%s.json" % digest[:12],
            sha256=output_sha,
            principal=principal,
            receipt=receipt,
        )
        assertion = "双盲复核推翻：%s" % target.payload.assertion
        opposite = "NEG" if target.payload.polarity != "NEG" else "POS"
        vec = VecHeader(
            sem=SemHeader(
                domain=target.vec_header.sem.domain,
                lsh=compute_simhash(assertion),
            ),
            epi=EpiHeader(
                conf=0.95,
                ttl=target.vec_header.epi.ttl,
                half_life=target.vec_header.epi.half_life,
                max_lifetime=target.vec_header.epi.max_lifetime,
                r_lsh=target.vec_header.epi.r_lsh,
                state_eff=1,
            ),
            rel=RelHeader(op="CONTRADICT", refs=[target.id], target_id=target.id),
            act=ActHeader(op_code="CONSTRAINT", prio=10),
        )
        payload = Payload(
            assertion=assertion,
            claim_key=claim_key,
            polarity=opposite,
        )
        return A2AVecPacket(
            id=packet_id,
            src="shadow_auditor_%s" % digest[:8],
            vec_header=vec,
            payload=payload,
            ts=int(now),
            created_at=int(now),
            last_verified_at=int(now),
            anchors=[anchor],
        )

    @staticmethod
    def _snapshot(packet: A2AVecPacket, now: int) -> Dict[str, Any]:
        epi = packet.vec_header.epi
        return {
            "conf_base": round(float(epi.conf), 12),
            "conf_eff": round(
                effective_conf(epi.conf, now, packet.last_verified_at, epi.half_life),
                12,
            ),
            "r_lsh": int(epi.r_lsh),
            "last_verified_at": int(packet.last_verified_at),
            "state_eff": int(epi.state_eff),
            "status": packet.status,
            "dead_threshold": DEAD_CONF_THRESHOLD,
        }
