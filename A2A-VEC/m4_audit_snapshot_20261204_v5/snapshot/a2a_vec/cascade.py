"""E7 downstream cascade re-verification for DERIVE chains (depth <= 8).

When an upstream packet is refuted / downgraded / expired, every DERIVE
descendant is re-derived and downgraded along ``refs``. The cascade only
ever lowers authority (never upgrades), is depth-bounded, cycle-safe and
idempotent, and writes all events under one batch id.

Python 3.9.6, pure stdlib.
"""

from typing import Any, Dict, List, Optional, Set, Tuple

from a2a_vec.epistemic import effective_conf, is_dead
from a2a_vec.ledger import DecisionLedger
from a2a_vec.schema import A2AVecPacket

MAX_DERIVE_DEPTH = 8
CASCADE_VERSION = "E7-v1.0.2|max_depth=8|downgrade_only"


class CascadeEngine:
    def __init__(
        self,
        store: Any,
        verifier: Any,
        ledger: Optional[DecisionLedger] = None,
    ) -> None:
        self.store = store
        self.verifier = verifier
        self.ledger = ledger if ledger is not None else DecisionLedger()

    # -- helpers -----------------------------------------------------------
    def _effective_upstream(self, pkt: A2AVecPacket) -> A2AVecPacket:
        """A superseded node is re-verified against its successor (append-only)."""
        if pkt.status == "SUPERSEDED" and pkt.superseded_by:
            successor = self.store.packets.get(pkt.superseded_by)
            if successor is not None:
                return successor
        return pkt

    def _children_index(self) -> Dict[str, List[str]]:
        index: Dict[str, List[str]] = {}
        for pkt_id in sorted(self.store.packets.keys()):
            pkt = self.store.packets[pkt_id]
            if pkt.vec_header.rel.op != "DERIVE":
                continue
            for ref in pkt.vec_header.rel.refs:
                index.setdefault(ref, []).append(pkt_id)
        return index

    def _derive_readonly(self, pkt: A2AVecPacket) -> Tuple[int, int, List[str]]:
        """Re-run E1 derivation without touching clocks (no decay reset)."""
        verdict, valid_machine, flags = self.verifier.verify_anchors(
            pkt.anchors, pkt.payload
        )
        if verdict != "OK":
            return 0, 0, flags
        principals = set()
        for anc in valid_machine:
            principals.add(anc.receipt.principal if anc.receipt else anc.principal)
        n_indep = len(principals)
        return (2 if n_indep >= 1 else 1), n_indep, flags

    @staticmethod
    def _batch_id(upstream_ids: List[str], now: int, reason: str) -> str:
        return "cascade|%s|%d|%s" % (reason, now, ",".join(sorted(upstream_ids)))

    # -- cascade -----------------------------------------------------------
    def cascade(
        self,
        upstream_ids: List[str],
        now: int,
        reason: str = "UPSTREAM_CHANGED",
    ) -> Dict[str, Any]:
        batch_id = self._batch_id(upstream_ids, now, reason)
        child_index = self._children_index()
        depth_of: Dict[str, int] = {}
        affected: List[Dict[str, Any]] = []
        events: List[Dict[str, Any]] = []
        depth_limited: List[str] = []
        cycles: List[str] = []

        queue: List[Tuple[int, str]] = [(0, uid) for uid in sorted(set(upstream_ids))]
        for _, uid in queue:
            depth_of[uid] = 0

        while queue:
            queue.sort()
            depth, node_id = queue.pop(0)
            if depth >= MAX_DERIVE_DEPTH:
                for child_id in child_index.get(node_id, []):
                    if child_id not in depth_of:
                        depth_of[child_id] = MAX_DERIVE_DEPTH + 1
                        depth_limited.append(child_id)
                        events.append(
                            {
                                "event": "CASCADE_DEPTH_LIMIT",
                                "packet_id": child_id,
                                "detail": {
                                    "batch_id": batch_id,
                                    "parent": node_id,
                                    "depth": MAX_DERIVE_DEPTH + 1,
                                    "ts": now,
                                },
                            }
                        )
                continue

            for child_id in sorted(child_index.get(node_id, [])):
                if child_id in depth_of:
                    if depth_of[child_id] <= depth + 1:
                        cycles.append(child_id)
                        events.append(
                            {
                                "event": "CASCADE_CYCLE_REJECTED",
                                "packet_id": child_id,
                                "detail": {
                                    "batch_id": batch_id,
                                    "parent": node_id,
                                    "ts": now,
                                },
                            }
                        )
                        continue

                child = self.store.packets.get(child_id)
                if child is None or child.vec_header.rel.op != "DERIVE":
                    continue

                new_depth = depth + 1
                depth_of[child_id] = new_depth
                own_state, n_indep, _flags = self._derive_readonly(child)
                refs = list(child.vec_header.rel.refs)
                upstream_pkts: List[Optional[A2AVecPacket]] = [
                    self.store.packets.get(ref) for ref in refs
                ]
                missing = any(up is None for up in upstream_pkts)
                dead_upstream = any(
                    is_dead(self._effective_upstream(up), now)
                    for up in upstream_pkts
                    if up is not None
                )

                if missing or dead_upstream:
                    new_state = 0
                    outcome = "CASCADE_INVALIDATED"
                    upstream_conf_cap = 0.85
                else:
                    effective_ups = [
                        self._effective_upstream(up) for up in upstream_pkts if up is not None
                    ]
                    up_min = min(u.vec_header.epi.state_eff for u in effective_ups)
                    new_state = min(own_state, up_min)
                    # A derived claim can never be more confident than its weakest
                    # upstream premise (CONTRADICT on the premise propagates downward).
                    upstream_conf_cap = min(
                        u.vec_header.epi.conf for u in effective_ups
                    )
                    outcome = "CASCADE_DOWNGRADE"

                cap = 0.85 if new_state <= 1 else 0.95
                cap = min(cap, upstream_conf_cap)
                new_conf = min(child.vec_header.epi.conf, cap)
                old_state = child.vec_header.epi.state_eff
                old_conf = child.vec_header.epi.conf

                if new_state >= old_state and new_conf >= old_conf:
                    # Stable authority: nothing to write. Still descend so that
                    # back-edges are detected and depth limits are exact.
                    queue.append((new_depth, child_id))
                    continue

                child.vec_header.epi.state_eff = new_state
                child.vec_header.epi.conf = new_conf
                if n_indep == 0:
                    child.n_independent = 0

                events.append(
                    {
                        "event": outcome,
                        "packet_id": child.id,
                        "detail": {
                            "batch_id": batch_id,
                            "trigger": reason,
                            "trigger_ids": sorted(set(upstream_ids)),
                            "depth": new_depth,
                            "state_before": old_state,
                            "state_after": new_state,
                            "conf_before": round(old_conf, 12),
                            "conf_after": round(new_conf, 12),
                            "ts": now,
                        },
                    }
                )
                affected.append(
                    {
                        "packet_id": child.id,
                        "depth": new_depth,
                        "state_before": old_state,
                        "state_after": new_state,
                        "conf_before": old_conf,
                        "conf_after": new_conf,
                        "outcome": outcome,
                    }
                )
                queue.append((new_depth, child_id))

        store_events = []
        for event in events:
            self.store.append_event(event["event"], event["packet_id"], event["detail"], now)
            store_events.append(event)

        if events:
            self.ledger.append(
                "E7_CASCADE",
                {
                    "cascade_version": CASCADE_VERSION,
                    "batch_id": batch_id,
                    "trigger": reason,
                    "trigger_ids": sorted(set(upstream_ids)),
                    "affected": affected,
                    "depth_limited": depth_limited,
                    "cycles": cycles,
                },
                now,
            )

        return {
            "batch_id": batch_id,
            "affected": affected,
            "depth_limited": depth_limited,
            "cycles": cycles,
            "events": events,
            "store_events": store_events,
        }