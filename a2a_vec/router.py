"""Routing, E4 3-level consistency, E5 append-only supersede, and E8-a arbitration (Python 3.9.6)."""

from typing import Any, Dict, Iterable, List, Optional, Tuple

from a2a_vec.anchors import AnchorVerifier
from a2a_vec.arbitration import ArbitrationManager
from a2a_vec.cascade import CascadeEngine
from a2a_vec.contradict import ContradictEngine
from a2a_vec.epistemic import authority_key, derive_state_and_apply, is_dead
from a2a_vec.ledger import DecisionLedger
from a2a_vec.schema import A2AVecPacket, canonical_assertion_hash
from a2a_vec.simhash import hamming_distance, normalize_text
from a2a_vec.store import EventStore


def check_consistency_e4(
    a: A2AVecPacket,
    b: A2AVecPacket,
    tol: float = 1e-6,
) -> str:
    """
    E4 / E4-a / E8-a three-level consistency & priority dispatch:
      1. L1 structured: same claim_key & opposite polarity -> "CONFLICT"
      2. L2 numeric: same data key diff > tol -> "CONFLICT"
      3. L3 canonical text exact match -> "EQUIVALENT"
      4. Fallback -> "UNRESOLVED"
    """
    pa, pb = a.payload, b.payload
    # L1
    if pa.claim_key and pb.claim_key and pa.claim_key == pb.claim_key:
        if (
            pa.polarity != pb.polarity
            and pa.polarity in ("POS", "NEG")
            and pb.polarity in ("POS", "NEG")
        ):
            return "CONFLICT"

    # L2
    if pa.data and pb.data:
        common_keys = sorted(set(pa.data.keys()) & set(pb.data.keys()))
        for k in common_keys:
            va, vb = pa.data[k], pb.data[k]
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
                if not isinstance(va, bool) and not isinstance(vb, bool):
                    if abs(va - vb) > tol:
                        return "CONFLICT"

    # L3
    if normalize_text(pa.assertion) == normalize_text(pb.assertion):
        if pa.polarity == pb.polarity:
            return "EQUIVALENT"
        if pa.polarity in ("POS", "NEG") and pb.polarity in ("POS", "NEG"):
            return "CONFLICT"

    return "UNRESOLVED"


class A2AVecRouter:
    def __init__(
        self,
        store: EventStore,
        verifier: AnchorVerifier,
        ledger: Optional[DecisionLedger] = None,
        cascade: Optional[CascadeEngine] = None,
        contradict: Optional[ContradictEngine] = None,
        arbitration: Optional[ArbitrationManager] = None,
    ) -> None:
        self.store = store
        self.verifier = verifier
        self.ledger = ledger if ledger is not None else DecisionLedger()
        self.cascade = (
            cascade
            if cascade is not None
            else CascadeEngine(store, verifier, ledger=self.ledger)
        )
        self.contradict = (
            contradict
            if contradict is not None
            else ContradictEngine(store, ledger=self.ledger, cascade=self.cascade)
        )
        self.arbitration = (
            arbitration
            if arbitration is not None
            else ArbitrationManager(
                store, verifier, ledger=self.ledger, cascade=self.cascade
            )
        )

    def _active_domain_candidates(
        self,
        domain: Tuple[int, int],
        now: int,
        events_out: List[str],
    ) -> List[A2AVecPacket]:
        """E2-a dead-zone pre-filter & E14 deterministic sorted full scan."""
        result: List[A2AVecPacket] = []
        for pkt_id in sorted(self.store.packets.keys()):
            pkt = self.store.packets[pkt_id]
            if pkt.vec_header.sem.domain != domain:
                continue
            if pkt.status in ("SUPERSEDED", "COLD"):
                continue
            if is_dead(pkt, now):
                events_out.append(f"EXPIRED_ENCOUNTERED:{pkt.id}")
                continue
            result.append(pkt)
        return result

    def ingest(self, pkt: A2AVecPacket, now: int) -> Dict[str, Any]:
        """
        Shared write path for ASSERT / UPDATE.
        Returns dict with status, flags, packet_id, events.
        """
        # Identity is append-only. Do this before touching clocks, even if
        # the caller passes the very same object that the store holds.
        previous = self.store.packets.get(pkt.id)
        if previous is not None:
            same = (pkt.src == previous.src and pkt.vec_header.rel == previous.vec_header.rel
                    and pkt.payload == previous.payload and pkt.vec_header.sem == previous.vec_header.sem)
            if same and pkt.vec_header.rel.op == "UPDATE":
                return dict(status="IDEMPOTENT_OK", flags=[], packet_id=pkt.id, events=[])
            if not same or pkt.vec_header.rel.op != "CONTRADICT" or previous is pkt:
                status = "IDEMPOTENT_OK" if same else "REJECT_ID_COLLISION"
                return dict(status=status, flags=[], packet_id=pkt.id, events=[])

        pkt.ts = now
        pkt.created_at = now

        status, flags = derive_state_and_apply(pkt, self.verifier, now)
        if status != "OK":
            self.store.append_event("REJECT", pkt.id, {"reason": status, "flags": flags}, now)
            # E6 dead-zone pre-shortcut must still land on the audit ledger.
            if pkt.vec_header.rel.op == "CONTRADICT" and status == "REJECT_EXPIRED":
                target_id = pkt.vec_header.rel.target_id
                if not target_id and pkt.vec_header.rel.refs:
                    target_id = pkt.vec_header.rel.refs[0]
                target = self.store.packets.get(target_id) if target_id else None
                if target is not None:
                    return self._handle_contradict(pkt, now, flags)
            return {"status": status, "flags": flags, "packet_id": pkt.id, "events": []}

        # Handle UPDATE (E5 / E5-a)
        if pkt.vec_header.rel.op == "UPDATE":
            return self._handle_update(pkt, now, flags)

        # Handle CONTRADICT (E6 / E6-a serial decision table)
        if pkt.vec_header.rel.op == "CONTRADICT":
            return self._handle_contradict(pkt, now, flags)

        # E14 deterministic full scan over domain neighbors
        scan_events: List[str] = []
        candidates = self._active_domain_candidates(pkt.vec_header.sem.domain, now, scan_events)

        conflicts: List[A2AVecPacket] = []
        equivalents: List[A2AVecPacket] = []
        unresolved: List[A2AVecPacket] = []

        for existing in candidates:
            if existing.id == pkt.id:
                continue
            dist = hamming_distance(pkt.vec_header.sem.lsh, existing.vec_header.sem.lsh)
            # E9: DEDUP comparison uses min(r_a, r_b)
            r_eff = min(pkt.vec_header.epi.r_lsh, existing.vec_header.epi.r_lsh)
            if dist <= r_eff:
                rel_kind = check_consistency_e4(pkt, existing)
                if rel_kind == "CONFLICT":
                    conflicts.append(existing)
                elif rel_kind == "EQUIVALENT":
                    equivalents.append(existing)
                else:
                    unresolved.append(existing)

        # E8-a explicit dispatch priority:
        # 1) L1/L2 conflict -> E8 arbitration (freeze gated by per-source rate limit)
        if conflicts:
            return self._freeze(pkt, conflicts, now, flags, scan_events)

        # 2) L3 exact equivalence -> DEDUP renew (ts only; never raise conf or reset last_verified_at)
        for eq in equivalents:
            if eq.src == pkt.src:
                eq.ts = now
                self.store.append_event(
                    "DEDUP_RENEW",
                    eq.id,
                    {"by_packet": pkt.id, "same_src": True},
                    now,
                )
                return {
                    "status": "DEDUP_RENEWED",
                    "flags": flags,
                    "packet_id": eq.id,
                    "events": scan_events,
                }

        # 3) Unresolved near-duplicate -> ingest + record NEAR_DUP_UNRESOLVED
        self.store.packets[pkt.id] = pkt
        if unresolved:
            self.store.append_event(
                "NEAR_DUP_UNRESOLVED",
                pkt.id,
                {"near_ids": [u.id for u in unresolved]},
                now,
            )
        self.store.append_event(
            "INGESTED",
            pkt.id,
            {"state_eff": pkt.vec_header.epi.state_eff, "conf": pkt.vec_header.epi.conf, "flags": flags},
            now,
        )
        return {
            "status": "INGESTED_OK",
            "flags": flags,
            "packet_id": pkt.id,
            "events": scan_events,
        }

    def _freeze(self, pkt, conflicts, now, flags, scan_events):
        parties = [pkt.id] + [c.id for c in conflicts]
        self.store.packets[pkt.id] = pkt
        freeze = self.arbitration.request_freeze(pkt.src, parties, now)
        if not freeze["allowed"]:
            self.store.append_event(
                "FREEZE_RATE_LIMITED_LEDGER_ONLY",
                pkt.id,
                {"conflict_ids": [c.id for c in conflicts], "flags": flags},
                now,
            )
            return {
                "status": "INGESTED_OK_RATE_LIMITED",
                "flags": flags + ["FREEZE_RATE_LIMITED"],
                "packet_id": pkt.id,
                "events": scan_events + ["FREEZE_RATE_LIMITED:%s" % pkt.src],
            }
        self.store.append_event(
            "ARBITRATE_FROZEN",
            pkt.id,
            {
                "conflict_ids": [c.id for c in conflicts],
                "case_id": freeze["case_id"],
                "flags": flags,
            },
            now,
        )
        return {
            "status": "FROZEN_FOR_ARBITRATION",
            "flags": flags,
            "packet_id": pkt.id,
            "case_id": freeze["case_id"],
            "events": scan_events,
        }

    def _handle_update(self, pkt: A2AVecPacket, now: int, flags: List[str]) -> Dict[str, Any]:
        def reply(status, **details):
            return dict(status=status, flags=flags, packet_id=pkt.id, events=[], **details)

        target_id = pkt.vec_header.rel.target_id
        old = self.store.packets.get(target_id)
        if not target_id or old is None:
            return reply("REJECT_TARGET_NOT_FOUND")
        if old.status != "ACTIVE" or old.superseded_by:
            return reply("REJECT_TARGET_LOCKED")
        if pkt.vec_header.sem.domain != old.vec_header.sem.domain:
            return reply("REJECT_CROSS_DOMAIN")

        expired = is_dead(old, now)
        if not expired:
            same_source = pkt.src == old.src
            if not same_source and not (pkt.payload.claim_key and old.payload.claim_key):
                return reply("REJECT_CROSS_SRC_NO_CLAIM_KEY")
            if pkt.payload.claim_key != old.payload.claim_key:
                return reply("REJECT_CLAIM_MISMATCH")
            if pkt.payload.polarity != old.payload.polarity:
                if same_source:
                    return reply("REJECT_SELF_CONTRADICTION")
                return self._freeze(pkt, [old], now, flags, [])
            new_epi, old_epi = pkt.vec_header.epi, old.vec_header.epi
            if same_source:
                if new_epi.state_eff < old_epi.state_eff or new_epi.conf < old_epi.conf:
                    return reply("REJECT_NON_MONOTONIC")
            else:
                if check_consistency_e4(pkt, old) == "CONFLICT":
                    return reply("REJECT_CONFLICT_USE_ARBITRATION")
                new_strength = (new_epi.state_eff, pkt.n_independent)
                old_strength = (old_epi.state_eff, old.n_independent)
                if new_strength == old_strength:
                    return reply("ARBITRATION_REQUIRED")
                if new_strength < old_strength:
                    return reply("REJECT_INSUFFICIENT_AUTHORITY")

        old.status = "SUPERSEDED"
        old.superseded_by = pkt.id
        self.store.packets[pkt.id] = pkt
        event = "REPLACED_EXPIRED" if expired else "SUPERSEDE"
        self.store.append_event(event, old.id, {"by": pkt.id}, now)
        cascade = self.cascade.cascade([old.id], now, reason=event)
        if expired:
            flags.append(event)
        result = reply("INGESTED_OK" if expired else "SUPERSEDED_OK", cascade=cascade)
        result["events"] = cascade["events"]
        return result

    def _handle_contradict(
        self,
        pkt: A2AVecPacket,
        now: int,
        flags: List[str],
    ) -> Dict[str, Any]:
        """E6 / E6-a: route a CONTRADICT through the serial decision table."""
        target_id = pkt.vec_header.rel.target_id
        if not target_id and pkt.vec_header.rel.refs:
            target_id = pkt.vec_header.rel.refs[0]
        if not target_id or target_id not in self.store.packets:
            self.store.append_event(
                "REJECT", pkt.id, {"reason": "REJECT_TARGET_NOT_FOUND"}, now
            )
            return {
                "status": "REJECT_TARGET_NOT_FOUND",
                "flags": flags,
                "packet_id": pkt.id,
                "events": [],
            }

        target = self.store.packets[target_id]
        result = self.contradict.apply(pkt, target, now)

        for event in result["events"]:
            self.store.append_event(
                event["event"], event["packet_id"], event["detail"], now
            )

        if result["decision"] != "REJECT_EXPIRED":
            self.store.packets.setdefault(pkt.id, pkt)

        return {
            "status": result["decision"],
            "flags": flags + result.get("flags", []),
            "packet_id": pkt.id,
            "target_id": target_id,
            "events": [e["event"] for e in result["events"]],
            "ledger_entry": result.get("ledger_entry"),
            "cascade": result.get("cascade"),
        }

    def resolve_arbitration_timeout_tie(self, pkt_a_id: str, pkt_b_id: str, now: int) -> Dict[str, Any]:
        """
        E8 / E8-a arbitration timeout tie-breaker & oscillation blocking:
        - Compare valid non-DISPUTED heterogeneous anchor count (principals).
        - On tie: dual downgrade state_eff=1, conf=min(base, 0.85), mark both bindings DISPUTED.
        """
        wanted = {pkt_a_id, pkt_b_id}
        for case_id in sorted(self.arbitration.cases.keys()):
            case = self.arbitration.cases[case_id]
            if set(case.parties) == wanted and case.status == "OPEN":
                return self.arbitration.resolve(case_id, now, force=True)

        pa = self.store.packets[pkt_a_id]
        pb = self.store.packets[pkt_b_id]

        if pa.n_independent != pb.n_independent:
            winner, loser = (pa, pb) if pa.n_independent > pb.n_independent else (pb, pa)
            winner.status = "ACTIVE"
            loser.status = "COLD"
            self._mark_packet_disputed(loser)
            self.store.append_event("ARBITRATION_RESOLVED", winner.id, {"loser": loser.id}, now)
            return {"outcome": "WINNER", "winner": winner.id, "loser": loser.id}

        # Tie -> dual downgrade + mark BOTH bindings DISPUTED (E8-a)
        for pkt in (pa, pb):
            pkt.vec_header.epi.state_eff = 1
            pkt.vec_header.epi.conf = min(pkt.vec_header.epi.conf, 0.85)
            pkt.n_independent = 0
            pkt.status = "ACTIVE"
            self._mark_packet_disputed(pkt)

        self.store.append_event("ARBITRATION_TIE_DUAL_DOWNGRADE", pa.id, {"peer": pb.id}, now)
        return {"outcome": "TIE_DUAL_DOWNGRADE", "packets": [pa.id, pb.id]}

    def _mark_packet_disputed(self, pkt: A2AVecPacket) -> None:
        ckey = pkt.payload.claim_key or f"fact:{canonical_assertion_hash(pkt.payload.assertion)}"
        for anc in pkt.anchors:
            if anc.kind != "MODEL":
                self.verifier.mark_disputed(anc.sha256, ckey)

    def query(self, domain: Tuple[int, int], lsh: str, now: int) -> List[A2AVecPacket]:
        """E9 query: candidate packet's r_lsh, sorted by E2 authority_key descending."""
        scan_events: List[str] = []
        candidates = self._active_domain_candidates(domain, now, scan_events)
        matched: List[A2AVecPacket] = []
        for pkt in candidates:
            if pkt.status != "ACTIVE":
                continue
            if hamming_distance(lsh, pkt.vec_header.sem.lsh) <= pkt.vec_header.epi.r_lsh:
                matched.append(pkt)
        matched.sort(key=lambda p: authority_key(p, now), reverse=True)
        return matched


    def query_many(
        self, requests: Iterable[Tuple[Tuple[int, int], str]], now: int,
    ) -> List[List[A2AVecPacket]]:
        """Repeated query(domain, lsh, now) over a stable store, in input order.

        No persistent cache. The next call observes changes to packet fields.
        """
        from a2a_vec.simhash import batch_neighbors

        requests = list(requests)
        groups = {}
        for pos, (domain, lsh) in enumerate(requests):
            groups.setdefault(domain, []).append((pos, int(lsh, 16)))
        results = [[] for _ in requests]
        if not groups:
            return results
        buckets = {domain: ([], [], []) for domain in groups}
        for pid, pkt in self.store.packets.items():
            domain = pkt.vec_header.sem.domain
            if pkt.status == "ACTIVE" and domain in buckets:
                ids, hashes, radii = buckets[domain]
                ids.append(pid)
                hashes.append(int(pkt.vec_header.sem.lsh, 16))
                radii.append(pkt.vec_header.epi.r_lsh)
        for domain, group in groups.items():
            ids, hashes, radii = buckets[domain]
            indices = batch_neighbors(hashes, radii, [q for _, q in group])
            for (pos, _), matches in zip(group, indices):
                # Apply time filters only to hits. Match the serial tie-break
                # (packet key ascending) before stable authority sort.
                hits = [self.store.packets[pid] for pid in sorted(ids[i] for i in matches)]
                live = [p for p in hits if not is_dead(p, now)]
                live.sort(key=lambda p: authority_key(p, now), reverse=True)
                results[pos] = live
        return results
