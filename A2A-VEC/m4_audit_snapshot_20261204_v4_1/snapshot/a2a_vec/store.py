"""Append-only JSONL event store and reproducible IntuitionGate (E10 / E12)."""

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
            "detail": detail,
        }
        self.events.append(rec)
        if self.jsonl_path:
            os.makedirs(os.path.dirname(self.jsonl_path), exist_ok=True)
            with open(self.jsonl_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")


class IntuitionGate:
    """E12 reproducible epsilon-greedy gate; never explores frozen/unverified/expired packets."""

    def __init__(self, seed: int = 42, epsilon: float = 0.05) -> None:
        self.rng = random.Random(seed)
        self.epsilon = epsilon
        self.decision_log: List[Dict[str, Any]] = []

    def decide(
        self,
        candidates: List[A2AVecPacket],
        now: int,
    ) -> Tuple[str, Optional[A2AVecPacket]]:
        eligible = [
            p
            for p in candidates
            if p.status == "ACTIVE"
            and p.vec_header.epi.state_eff >= 2
            and not is_dead(p, now)
        ]
        if not eligible:
            self.decision_log.append(
                {"ts": now, "mode": "SYSTEM2_FALLBACK", "packet_id": None, "epsilon": self.epsilon}
            )
            return "SYSTEM2_FALLBACK", None

        top_pkt = eligible[0]
        r = self.rng.random()
        if r < self.epsilon:
            self.decision_log.append(
                {
                    "ts": now,
                    "mode": "EXPLORE_SYSTEM2",
                    "packet_id": top_pkt.id,
                    "epsilon": self.epsilon,
                    "rand": r,
                }
            )
            return "EXPLORE_SYSTEM2", top_pkt

        self.decision_log.append(
            {
                "ts": now,
                "mode": "EXPLOIT_SYSTEM1",
                "packet_id": top_pkt.id,
                "epsilon": self.epsilon,
                "rand": r,
            }
        )
        return "EXPLOIT_SYSTEM1", top_pkt
