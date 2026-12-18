"""E7 deterministic bounded re-verification of downstream DERIVE packets."""
from collections import deque
from typing import Any, Dict, List, Optional

from a2a_vec.epistemic import is_dead
from a2a_vec.ledger import DecisionLedger

MAX_DERIVE_DEPTH = 8
CASCADE_VERSION = "E7-v1.0.2|max_depth=8|downgrade_only"


class CascadeEngine:
    def __init__(self, store: Any, verifier: Any, ledger: Optional[DecisionLedger] = None) -> None:
        self.store = store
        self.verifier = verifier
        self.ledger = ledger if ledger is not None else DecisionLedger()

    def _upstream(self, pid):
        seen = set()
        while True:
            pkt = self.store.packets.get(pid)
            if not pkt or pkt.status != "SUPERSEDED":
                return pkt
            if pid in seen:
                return None
            seen.add(pid)
            pid = pkt.superseded_by

    def _children_index(self):
        children = {}
        for pid in sorted(self.store.packets):
            rel = self.store.packets[pid].vec_header.rel
            if rel.op == "DERIVE":
                for ref in sorted(set(rel.refs)):
                    children.setdefault(ref, []).append(pid)
                    # A reference to a tombstone depends on its live successor.
                    latest = self._upstream(ref)
                    if latest and latest.id != ref:
                        children.setdefault(latest.id, []).append(pid)
        return children

    @staticmethod
    def _ordered(roots, children, depths, cycle):
        """Iterative DFS. Only an edge to the current path proves a cycle."""
        seen, path, order = set(), set(), []
        stack = [(None, root, False) for root in reversed(roots)]
        while stack:
            parent, node, done = stack.pop()
            if done:
                path.remove(node)
                order.append(node)
            elif node in path:
                cycle(parent, node)
            elif node not in seen and depths.get(node, 9) <= MAX_DERIVE_DEPTH:
                seen.add(node)
                path.add(node)
                stack.append((parent, node, True))
                stack.extend((node, child, False) for child in reversed(children.get(node, [])))
        return reversed(order)

    def cascade(self, upstream_ids: List[str], now: int,
                reason: str = "UPSTREAM_CHANGED") -> Dict[str, Any]:
        roots = sorted(set(upstream_ids))
        batch = "cascade|%s|%d|%s" % (reason, now, ",".join(roots))
        children = self._children_index()
        affected, events, limited, cycles = [], [], [], []

        def emit(event, pid, **fields):
            detail = dict(batch_id=batch, ts=now, **fields)
            events.append(dict(event=event, packet_id=pid, detail=detail))
            self.store.append_event(event, pid, detail, now)

        def cycle(parent, child):
            cycles.append(child)
            emit("CASCADE_CYCLE_REJECTED", child, parent=parent)

        # Breadth first gives minimum hop count. Visit each reachable node once.
        depths = dict.fromkeys(roots, 0)
        queue = deque(roots)
        while queue:
            parent = queue.popleft()
            for child in children.get(parent, ()):
                if child in depths:
                    continue
                depths[child] = depths[parent] + 1
                if depths[child] > MAX_DERIVE_DEPTH:
                    limited.append(child)
                    emit("CASCADE_DEPTH_LIMIT", child, parent=parent, depth=depths[child])
                else:
                    queue.append(child)

        # On a DAG, reverse finishing order puts every premise before its users.
        for pid in self._ordered(roots, children, depths, cycle):
            if not depths[pid]:
                continue
            pkt = self.store.packets[pid]
            epi = pkt.vec_header.epi
            verdict, valid, _ = self.verifier.verify_anchors(pkt.anchors, pkt.payload)
            own = (2 if valid else 1) if verdict == "OK" else 0
            parents = [self._upstream(ref) for ref in pkt.vec_header.rel.refs]
            invalid = any(p is None or is_dead(p, now) for p in parents)
            if invalid:
                state, cap = 0, 0.85
                outcome = "CASCADE_INVALIDATED"
            else:
                state = min(epi.state_eff, own, *(p.vec_header.epi.state_eff for p in parents))
                cap = min(0.85 if state <= 1 else 0.95, *(p.vec_header.epi.conf for p in parents))
                outcome = "CASCADE_DOWNGRADE"
            conf = min(epi.conf, cap)
            if state == epi.state_eff and conf == epi.conf:
                continue
            delta = dict(depth=depths[pid], state_before=epi.state_eff, state_after=state,
                         conf_before=epi.conf, conf_after=conf)
            affected.append(dict(packet_id=pid, outcome=outcome, **delta))
            epi.state_eff, epi.conf = state, conf
            if not valid:
                pkt.n_independent = 0
            delta.update(conf_before=round(delta["conf_before"], 12), conf_after=round(conf, 12))
            emit(outcome, pid, trigger=reason, trigger_ids=roots, **delta)

        result = dict(batch_id=batch, affected=affected, depth_limited=limited, cycles=cycles)
        if events:
            self.ledger.append("E7_CASCADE", dict(cascade_version=CASCADE_VERSION,
                               trigger=reason, trigger_ids=roots, **result), now)
        return dict(events=events, store_events=list(events), **result)
