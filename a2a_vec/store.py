"""Append-only JSONL event store and reproducible IntuitionGate (E10 / E12)."""

from copy import deepcopy
import json
import os
import random
from typing import Any, Dict, List, Optional, Tuple

from a2a_vec.epistemic import is_dead
from a2a_vec.schema import A2AVecPacket


class EventStore:
    def __init__(self, jsonl_path: Optional[str] = None) -> None:
        self.jsonl_path = jsonl_path
        self.packets: Dict[str, A2AVecPacket] = {}
        self.events: List[Dict[str, Any]] = []

    def append_event(
        self,
        event_type: str,
        packet_id: str,
        detail: Dict[str, Any],
        ts: int,
    ) -> None:
        rec = {
            "ts": ts,
            "event": event_type,
            "packet_id": packet_id,
            "detail": deepcopy(detail),
        }
        if self.jsonl_path:
            os.makedirs(os.path.dirname(self.jsonl_path) or ".", exist_ok=True)
            with open(self.jsonl_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.events.append(rec)


class IntuitionGate:
    """E12 reproducible epsilon-greedy gate; never explores frozen/unverified/expired packets."""

    def __init__(self, seed: int = 42, epsilon: float = 0.05) -> None:
        if type(epsilon) not in (int, float) or not 0 <= epsilon <= 1:
            raise ValueError("epsilon must be in [0, 1]")
        self.rng = random.Random(seed)
        self.epsilon = epsilon
        self.decision_log: List[Dict[str, Any]] = []

    def decide(
        self,
        candidates: List[A2AVecPacket],
        now: int,
    ) -> Tuple[str, Optional[A2AVecPacket]]:
        top_pkt = next((p for p in candidates if p.status == "ACTIVE"
                        and p.vec_header.epi.state_eff >= 2 and not is_dead(p, now)), None)
        decision = {"ts": now, "packet_id": None, "mode": "SYSTEM2_FALLBACK", "epsilon": self.epsilon}
        if top_pkt is not None:
            r = self.rng.random()
            mode = "EXPLORE_SYSTEM2" if r < self.epsilon else "EXPLOIT_SYSTEM1"
            decision.update(mode=mode, packet_id=top_pkt.id, rand=r)
        self.decision_log.append(decision)
        return decision["mode"], top_pkt
