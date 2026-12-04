"""E8 / E8-a arbitration lifecycle: 72h SLA, tie-break chain, oscillation block,
per-source freeze-induced rate limiting, and full decision ledger.

M1 semi-automatic arbitration:
  * manual ruling (``manual_winner``),
  * high-authority automatic ruling (state_eff differs),
  * 72h SLA timeout default ruling (heterogeneous anchor count, then dual downgrade).

Python 3.9.6, pure stdlib.
"""

import hashlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from a2a_vec.epistemic import is_dead
from a2a_vec.ledger import DecisionLedger
from a2a_vec.schema import A2AVecPacket, canonical_assertion_hash

SLA_SECONDS = 72 * 3600
FREEZE_LIMIT = 3
FREEZE_WINDOW_SECONDS = 3600
ARBITRATION_VERSION = "E8A-v1.0.2|sla=72h|tie=dual_downgrade|freeze_limit=3/3600s"

OUTCOME_WINNER = "WINNER"
OUTCOME_TIE_DUAL_DOWNGRADE = "TIE_DUAL_DOWNGRADE"
OUTCOME_ALREADY_RESOLVED = "ALREADY_RESOLVED"
OUTCOME_NOT_DUE = "NOT_DUE"


@dataclass
class ArbitrationCase:
    case_id: str
    parties: List[str]
    opened_at: int
    deadline: int
    source: str
    status: str = "OPEN"
    outcome: Optional[str] = None
    winner: Optional[str] = None
    loser: Optional[str] = None
    resolved_at: Optional[int] = None
    anchor_counts: Dict[str, int] = field(default_factory=dict)


class ArbitrationManager:
    def __init__(
        self,
        store: Any,
        verifier: Any,
        ledger: Optional[DecisionLedger] = None,
        cascade: Optional[Any] = None,
        sla_seconds: int = SLA_SECONDS,
        freeze_limit: int = FREEZE_LIMIT,
        freeze_window: int = FREEZE_WINDOW_SECONDS,
    ) -> None:
        self.store = store
        self.verifier = verifier
        self.ledger = ledger if ledger is not None else DecisionLedger()
        self.cascade = cascade
        self.sla_seconds = sla_seconds
        self.freeze_limit = freeze_limit
        self.freeze_window = freeze_window
        self.cases: Dict[str, ArbitrationCase] = {}
        self.source_freezes: Dict[str, List[int]] = {}

    # -- freeze-induced rate limiting (anti suppression-by-freezing) --------
    def _prune(self, source: str, now: int) -> List[int]:
        history = [t for t in self.source_freezes.get(source, []) if now - t < self.freeze_window]
        self.source_freezes[source] = history
        return history

    def check_freeze_allowed(self, source: str, now: int) -> bool:
        return len(self._prune(source, now)) < self.freeze_limit

    def _case_id(self, parties: List[str], now: int) -> str:
        raw = "%s|%d|%s" % (ARBITRATION_VERSION, now, ",".join(sorted(parties)))
        return "case_%s" % hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]

    def request_freeze(
        self,
        source: str,
        packet_ids: List[str],
        now: int,
    ) -> Dict[str, Any]:
        """Gate every E8 freeze. Returns allowed=False when the source is throttled."""
        parties = sorted(set(packet_ids))
        history = self._prune(source, now)
        if len(history) >= self.freeze_limit:
            self.store.append_event(
                "FREEZE_RATE_LIMITED",
                parties[0],
                {
                    "source": source,
                    "freezes_in_window": len(history),
                    "limit": self.freeze_limit,
                    "window": self.freeze_window,
                    "ts": now,
                },
                now,
            )
            self.ledger.append(
                "E8_FREEZE_RATE_LIMITED",
                {
                    "arbitration_version": ARBITRATION_VERSION,
                    "source": source,
                    "parties": parties,
                    "freezes_in_window": len(history),
                    "limit": self.freeze_limit,
                    "window": self.freeze_window,
                },
                now,
            )
            return {"allowed": False, "reason": "RATE_LIMITED", "case_id": None}

        history.append(now)
        self.source_freezes[source] = history

        case_id = self._case_id(parties, now)
        case = ArbitrationCase(
            case_id=case_id,
            parties=parties,
            opened_at=now,
            deadline=now + self.sla_seconds,
            source=source,
        )
        self.cases[case_id] = case

        for packet_id in parties:
            pkt = self.store.packets.get(packet_id)
            if pkt is not None:
                pkt.status = "FROZEN"

        self.store.append_event(
            "ARBITRATION_OPENED",
            parties[0],
            {"case_id": case_id, "parties": parties, "deadline": case.deadline, "ts": now},
            now,
        )
        self.ledger.append(
            "E8_CASE_OPENED",
            {
                "arbitration_version": ARBITRATION_VERSION,
                "case_id": case_id,
                "parties": parties,
                "opened_at": now,
                "deadline": case.deadline,
                "source": source,
            },
            now,
        )
        return {"allowed": True, "reason": "FROZEN", "case_id": case_id}

    # -- anchor counting (non-DISPUTED, principal-deduplicated) ------------
    def valid_anchor_count(self, pkt: A2AVecPacket) -> int:
        claim_key = pkt.payload.claim_key or "fact:%s" % canonical_assertion_hash(
            pkt.payload.assertion
        )
        principals = set()
        for anc in pkt.anchors:
            if anc.kind == "MODEL":
                continue
            if anc.receipt is None:
                continue
            if (anc.sha256, claim_key) in self.verifier.disputed_bindings:
                continue
            principals.add(anc.receipt.principal)
        return len(principals)

    def _mark_disputed(self, pkt: A2AVecPacket) -> List[str]:
        claim_key = pkt.payload.claim_key or "fact:%s" % canonical_assertion_hash(
            pkt.payload.assertion
        )
        marked = []
        for anc in pkt.anchors:
            if anc.kind == "MODEL":
                continue
            self.verifier.mark_disputed(anc.sha256, claim_key)
            marked.append(anc.sha256)
        return marked

    def _downgrade(self, pkt: A2AVecPacket, now: int) -> None:
        pkt.vec_header.epi.state_eff = min(pkt.vec_header.epi.state_eff, 1)
        pkt.vec_header.epi.conf = min(pkt.vec_header.epi.conf, 0.85)
        pkt.n_independent = 0

    # -- resolution --------------------------------------------------------
    def resolve(
        self,
        case_id: str,
        now: int,
        manual_winner: Optional[str] = None,
        force: bool = False,
    ) -> Dict[str, Any]:
        case = self.cases.get(case_id)
        if case is None:
            return {"outcome": "UNKNOWN_CASE", "case_id": case_id}

        if case.status == "RESOLVED":
            return {
                "outcome": OUTCOME_ALREADY_RESOLVED,
                "case_id": case_id,
                "resolved_outcome": case.outcome,
                "winner": case.winner,
                "loser": case.loser,
            }

        if not force and manual_winner is None and now < case.deadline:
            return {
                "outcome": OUTCOME_NOT_DUE,
                "case_id": case_id,
                "deadline": case.deadline,
                "remaining": case.deadline - now,
            }

        packets = {pid: self.store.packets.get(pid) for pid in case.parties}
        counts = {
            pid: (self.valid_anchor_count(pkt) if pkt is not None else 0)
            for pid, pkt in packets.items()
        }
        case.anchor_counts = counts

        if manual_winner is not None:
            if manual_winner not in packets:
                return {"outcome": "INVALID_WINNER", "case_id": case_id}
            return self._decide(case, manual_winner, "MANUAL", now)

        ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if len(ordered) == 2 and ordered[0][1] > ordered[1][1]:
            return self._decide(case, ordered[0][0], "SLA_ANCHOR_COUNT", now)

        return self._tie(case, now)

    def try_auto_resolve(self, case_id: str, now: int) -> Dict[str, Any]:
        """High-authority automatic ruling: strict state_eff difference, no SLA wait."""
        case = self.cases.get(case_id)
        if case is None or case.status == "RESOLVED":
            return {"outcome": "SKIPPED", "case_id": case_id}
        packets = {pid: self.store.packets.get(pid) for pid in case.parties}
        states = {
            pid: (pkt.vec_header.epi.state_eff if pkt is not None else -1)
            for pid, pkt in packets.items()
        }
        ordered = sorted(states.items(), key=lambda kv: (-kv[1], kv[0]))
        if len(ordered) == 2 and ordered[0][1] > ordered[1][1]:
            return self._decide(case, ordered[0][0], "AUTO_HIGH_AUTHORITY", now)
        return {"outcome": "SKIPPED", "case_id": case_id}

    def sweep(self, now: int) -> List[Dict[str, Any]]:
        results = []
        for case_id in sorted(self.cases.keys()):
            case = self.cases[case_id]
            if case.status != "OPEN" or now < case.deadline:
                continue
            results.append(self.resolve(case_id, now))
        return results

    def _decide(
        self,
        case: ArbitrationCase,
        winner_id: str,
        mode: str,
        now: int,
    ) -> Dict[str, Any]:
        loser_id = [pid for pid in case.parties if pid != winner_id][0]
        winner = self.store.packets.get(winner_id)
        loser = self.store.packets.get(loser_id)

        if winner is not None:
            winner.status = "ACTIVE"

        marked: List[str] = []
        if loser is not None:
            marked = self._mark_disputed(loser)
            self._downgrade(loser, now)
            loser.status = "COLD"

        case.status = "RESOLVED"
        case.outcome = OUTCOME_WINNER
        case.winner = winner_id
        case.loser = loser_id
        case.resolved_at = now

        self.store.append_event(
            "ARBITRATION_RESOLVED",
            winner_id,
            {
                "case_id": case.case_id,
                "mode": mode,
                "loser": loser_id,
                "disputed_anchors": marked,
                "anchor_counts": case.anchor_counts,
                "ts": now,
            },
            now,
        )
        entry = self.ledger.append(
            "E8_RESOLVED",
            {
                "arbitration_version": ARBITRATION_VERSION,
                "case_id": case.case_id,
                "mode": mode,
                "outcome": OUTCOME_WINNER,
                "winner": winner_id,
                "loser": loser_id,
                "anchor_counts": case.anchor_counts,
                "disputed_anchors": marked,
                "opened_at": case.opened_at,
                "deadline": case.deadline,
                "resolved_at": now,
                "sla_met": now >= case.deadline,
            },
            now,
        )

        cascade_result = None
        if self.cascade is not None and loser is not None:
            cascade_result = self.cascade.cascade(
                [loser_id], now, reason="ARBITRATION_LOSER_DOWNGRADE"
            )

        return {
            "outcome": OUTCOME_WINNER,
            "case_id": case.case_id,
            "winner": winner_id,
            "loser": loser_id,
            "mode": mode,
            "anchor_counts": case.anchor_counts,
            "disputed_anchors": marked,
            "ledger_entry": entry,
            "cascade": cascade_result,
        }

    def _tie(self, case: ArbitrationCase, now: int) -> Dict[str, Any]:
        events: List[Dict[str, Any]] = []
        marked_all: Dict[str, List[str]] = {}
        for packet_id in case.parties:
            pkt = self.store.packets.get(packet_id)
            if pkt is None:
                continue
            marked_all[packet_id] = self._mark_disputed(pkt)
            self._downgrade(pkt, now)
            pkt.status = "ACTIVE"  # unfreeze

        case.status = "RESOLVED"
        case.outcome = OUTCOME_TIE_DUAL_DOWNGRADE
        case.resolved_at = now

        events.append(
            {
                "event": "ARBITRATION_TIE_DUAL_DOWNGRADE",
                "packet_id": case.parties[0],
                "detail": {
                    "case_id": case.case_id,
                    "parties": case.parties,
                    "anchor_counts": case.anchor_counts,
                    "ts": now,
                },
            }
        )
        for event in events:
            self.store.append_event(event["event"], event["packet_id"], event["detail"], now)

        entry = self.ledger.append(
            "E8_RESOLVED",
            {
                "arbitration_version": ARBITRATION_VERSION,
                "case_id": case.case_id,
                "mode": "SLA_TIE",
                "outcome": OUTCOME_TIE_DUAL_DOWNGRADE,
                "parties": case.parties,
                "anchor_counts": case.anchor_counts,
                "disputed_anchors": marked_all,
                "opened_at": case.opened_at,
                "deadline": case.deadline,
                "resolved_at": now,
                "sla_met": now >= case.deadline,
                "conf_after": {
                    pid: round(self.store.packets[pid].vec_header.epi.conf, 12)
                    for pid in case.parties
                    if pid in self.store.packets
                },
            },
            now,
        )

        cascade_result = None
        if self.cascade is not None:
            cascade_result = self.cascade.cascade(
                list(case.parties), now, reason="ARBITRATION_TIE_DUAL_DOWNGRADE"
            )

        return {
            "outcome": OUTCOME_TIE_DUAL_DOWNGRADE,
            "case_id": case.case_id,
            "packets": list(case.parties),
            "anchor_counts": case.anchor_counts,
            "disputed_anchors": marked_all,
            "ledger_entry": entry,
            "cascade": cascade_result,
        }

    # -- query helpers -----------------------------------------------------
    def open_cases(self) -> List[ArbitrationCase]:
        return [self.cases[cid] for cid in sorted(self.cases) if self.cases[cid].status == "OPEN"]