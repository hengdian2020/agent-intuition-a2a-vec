"""E6 / E6-a CONTRADICT serial decision table and Q-B penalty engine.

Serial AND, one table (no scattered clauses):

    dead-zone pre-shortcut
      -> refuter.state_eff >= 2 (CONTRADICT must carry a real machine anchor)
      -> refuter.state_eff >= target.state_eff hard gate
      -> theta suspension (weak winner vs strong loser)
      -> Q-B penalty (alpha=0.5 on BASE conf, idempotent, no floor)
      -> r_lsh = max(2, r_lsh - 2) (idempotent per (refuter, target))

Any gate that fails yields a SUSPEND trace; nothing is silently skipped.
Python 3.9.6, pure stdlib.
"""

from typing import Any, Dict, List, Optional, Tuple

from a2a_vec.epistemic import DEAD_CONF_THRESHOLD, effective_conf, is_dead
from a2a_vec.ledger import DecisionLedger
from a2a_vec.schema import A2AVecPacket

# --- Signed policy parameters (M1b 参数签认包) ---------------------------------
ALPHA = 0.5
W_STATE = {0: 0.25, 1: 0.5, 2: 1.0, 3: 1.0}
THETA_WEAK = 0.50
THETA_STRONG = 0.70
MARGIN = 0.15
R_LSH_FLOOR = 2
R_LSH_STEP = 2
FORMULA_VERSION = "QB-v1.0.2|alpha=0.5|w_state=0.25/0.5/1.0"

DECISION_DOWNGRADED = "CONTRADICT_DOWNGRADED"
DECISION_SUSPENDED = "SUSPENDED"
DECISION_THETA_SUSPENDED = "THETA_SUSPENDED"
DECISION_REJECT_EXPIRED = "REJECT_EXPIRED"
DECISION_EXPIRED_ENCOUNTERED = "EXPIRED_ENCOUNTERED"
DECISION_IDEMPOTENT = "IDEMPOTENT_OK"
DECISION_SAME_SOURCE = "SAME_SOURCE_IGNORED"
DECISION_TARGET_LOCKED = "TARGET_IN_ARBITRATION"


class ContradictEngine:
    def __init__(
        self,
        store: Any,
        ledger: Optional[DecisionLedger] = None,
        cascade: Optional[Any] = None,
    ) -> None:
        self.store = store
        self.ledger = ledger if ledger is not None else DecisionLedger()
        self.cascade = cascade
        # Idempotency: Q-B formula once per (target_id, challenger identity)
        self._penalised: set = set()
        # Idempotency: radius tightening once per concrete (refuter_id, target_id)
        self._tightened: set = set()
        # Re-verification work queue produced by suspensions
        self.pending_reverify: List[Dict[str, Any]] = []

    # -- helpers -----------------------------------------------------------
    @staticmethod
    def conf_eff(pkt: A2AVecPacket, now: int) -> float:
        epi = pkt.vec_header.epi
        return effective_conf(epi.conf, now, pkt.last_verified_at, epi.half_life)

    @staticmethod
    def _principals(pkt: A2AVecPacket) -> set:
        out = set()
        for anc in pkt.anchors:
            if anc.kind == "MODEL":
                continue
            if anc.receipt is not None:
                out.add(anc.receipt.principal)
            else:
                out.add(anc.principal)
        return out

    def independence(self, refuter: A2AVecPacket, target: A2AVecPacket) -> Tuple[int, str]:
        """ind(c,t) in {0,1}: same-source echo and unresolved near-dup cannot self-contradict."""
        if refuter.src == target.src:
            return 0, "SAME_SRC"
        if refuter.status == "NEAR_DUP_UNRESOLVED" or target.status == "NEAR_DUP_UNRESOLVED":
            return 0, "NEAR_DUP_UNRESOLVED"
        c_principals = self._principals(refuter)
        t_principals = self._principals(target)
        if not c_principals:
            return 0, "REFUTER_NO_MACHINE_ANCHOR"
        if c_principals <= t_principals:
            return 0, "SAME_PRINCIPAL_SET"
        return 1, "INDEPENDENT"

    def _suspend(self, pkt: A2AVecPacket, reason: str, now: int) -> List[Dict[str, Any]]:
        events = []
        if pkt.status != "SUSPENDED":
            pkt.status = "SUSPENDED"
            events.append(
                {
                    "event": "SUSPEND",
                    "packet_id": pkt.id,
                    "detail": {"reason": reason, "ts": now},
                }
            )
        self.pending_reverify.append(
            {"packet_id": pkt.id, "reason": reason, "ts": now, "status": "PENDING"}
        )
        return events

    def _record(self, payload: Dict[str, Any], now: int) -> Dict[str, Any]:
        payload["formula_version"] = FORMULA_VERSION
        payload["alpha"] = ALPHA
        payload["theta_weak"] = THETA_WEAK
        payload["theta_strong"] = THETA_STRONG
        payload["dead_conf_threshold"] = DEAD_CONF_THRESHOLD
        return self.ledger.append("E6_CONTRADICT", payload, now)

    # -- the decision table ------------------------------------------------
    def apply(
        self,
        refuter: A2AVecPacket,
        target: A2AVecPacket,
        now: int,
    ) -> Dict[str, Any]:
        epi_c = refuter.vec_header.epi
        epi_t = target.vec_header.epi
        c_eff = self.conf_eff(refuter, now)
        t_eff = self.conf_eff(target, now)
        base_before = epi_t.conf
        r_before = epi_t.r_lsh

        base_record: Dict[str, Any] = {
            "refuter_id": refuter.id,
            "refuter_src": refuter.src,
            "target_id": target.id,
            "s_c": epi_c.state_eff,
            "s_t": epi_t.state_eff,
            "conf_eff_c": round(c_eff, 12),
            "conf_eff_t": round(t_eff, 12),
            "conf_base_before": round(base_before, 12),
            "r_lsh_before": r_before,
            "idempotent_replay": False,
        }

        # 0) dead-zone pre-shortcut (E2-a): corpses never enter SUSPENDED
        if is_dead(refuter, now):
            payload = dict(base_record, decision=DECISION_REJECT_EXPIRED, reason="REFUTER_DEAD")
            entry = self._record(payload, now)
            return {
                "decision": DECISION_REJECT_EXPIRED,
                "flags": ["REFUTER_DEAD"],
                "events": [
                    {
                        "event": "REJECT",
                        "packet_id": refuter.id,
                        "detail": {"reason": DECISION_REJECT_EXPIRED, "ts": now},
                    }
                ],
                "ledger_entry": entry,
                "target_mutated": False,
            }

        if is_dead(target, now):
            payload = dict(base_record, decision=DECISION_EXPIRED_ENCOUNTERED, reason="TARGET_DEAD")
            entry = self._record(payload, now)
            return {
                "decision": DECISION_EXPIRED_ENCOUNTERED,
                "flags": ["EXPIRED_ENCOUNTERED"],
                "events": [
                    {
                        "event": "EXPIRED_ENCOUNTERED",
                        "packet_id": target.id,
                        "detail": {"by": refuter.id, "ts": now},
                    }
                ],
                "ledger_entry": entry,
                "target_mutated": False,
            }

        # Frozen target is already in E8 arbitration: no double penalty.
        if target.status in ("FROZEN", "SUSPENDED"):
            payload = dict(base_record, decision=DECISION_TARGET_LOCKED, reason=target.status)
            entry = self._record(payload, now)
            return {
                "decision": DECISION_TARGET_LOCKED,
                "flags": ["TARGET_LOCKED"],
                "events": [],
                "ledger_entry": entry,
                "target_mutated": False,
            }

        # 1) CONTRADICT must itself carry a valid machine anchor (state_eff >= 2)
        if epi_c.state_eff < 2:
            events = self._suspend(refuter, "CONTRADICT_UNANCHORED", now)
            payload = dict(base_record, decision=DECISION_SUSPENDED, reason="CONTRADICT_UNANCHORED")
            entry = self._record(payload, now)
            return {
                "decision": DECISION_SUSPENDED,
                "flags": ["CONTRADICT_UNANCHORED"],
                "events": events,
                "ledger_entry": entry,
                "target_mutated": False,
            }

        # 2) hard gate: unverified assertions never erode verified measurement
        if epi_c.state_eff < epi_t.state_eff:
            events = self._suspend(refuter, "LOWER_TIER_REFUTER", now)
            payload = dict(base_record, decision=DECISION_SUSPENDED, reason="LOWER_TIER_REFUTER")
            entry = self._record(payload, now)
            return {
                "decision": DECISION_SUSPENDED,
                "flags": ["LOWER_TIER_REFUTER"],
                "events": events,
                "ledger_entry": entry,
                "target_mutated": False,
            }

        # 3) theta: weak winner vs strong loser -> freeze both, no Q-B penalty
        if epi_c.state_eff > epi_t.state_eff and c_eff < THETA_WEAK and t_eff >= THETA_STRONG:
            events = self._suspend(refuter, "THETA_ASYMMETRY", now)
            events += self._suspend(target, "THETA_ASYMMETRY", now)
            payload = dict(base_record, decision=DECISION_THETA_SUSPENDED, reason="THETA_ASYMMETRY")
            entry = self._record(payload, now)
            return {
                "decision": DECISION_THETA_SUSPENDED,
                "flags": ["THETA_ASYMMETRY"],
                "events": events,
                "ledger_entry": entry,
                "target_mutated": False,
            }

        # 4) Q-B penalty
        ind, ind_reason = self.independence(refuter, target)
        key = (target.id, refuter.src)
        w_state = W_STATE.get(epi_c.state_eff, 1.0)

        if ind == 0:
            payload = dict(
                base_record,
                decision=DECISION_SAME_SOURCE,
                reason=ind_reason,
                ind=ind,
                ind_reason=ind_reason,
                w_state=w_state,
                factor=1.0,
                conf_base_after=base_before,
                r_lsh_after=r_before,
            )
            entry = self._record(payload, now)
            return {
                "decision": DECISION_SAME_SOURCE,
                "flags": ["INDEPENDENCE_ZERO"],
                "events": [
                    {
                        "event": "SAME_SOURCE_CONTRADICT_IGNORED",
                        "packet_id": target.id,
                        "detail": {"by": refuter.id, "reason": ind_reason, "ts": now},
                    }
                ],
                "ledger_entry": entry,
                "target_mutated": False,
            }

        if key in self._penalised:
            payload = dict(
                base_record,
                decision=DECISION_IDEMPOTENT,
                reason="REPLAY_SAME_CHALLENGER",
                ind=ind,
                ind_reason=ind_reason,
                w_state=w_state,
                factor=1.0,
                conf_base_after=base_before,
                r_lsh_after=r_before,
                idempotent_replay=True,
            )
            entry = self._record(payload, now)
            return {
                "decision": DECISION_IDEMPOTENT,
                "flags": ["IDEMPOTENT_REPLAY"],
                "events": [
                    {
                        "event": "CONTRADICT_REPLAY_IGNORED",
                        "packet_id": target.id,
                        "detail": {"by": refuter.id, "ts": now},
                    }
                ],
                "ledger_entry": entry,
                "target_mutated": False,
            }

        factor = 1.0 - ALPHA * w_state * c_eff * ind
        if factor < 0.0:
            factor = 0.0
        new_base = base_before * factor
        self._penalised.add(key)
        epi_t.conf = new_base  # acts on BASE; conf_eff is always recomputed
        # last_verified_at is deliberately untouched (no decay reset)

        r_after = r_before
        if (refuter.id, target.id) not in self._tightened:
            self._tightened.add((refuter.id, target.id))
            r_after = max(R_LSH_FLOOR, r_before - R_LSH_STEP)
            epi_t.r_lsh = r_after

        events: List[Dict[str, Any]] = [
            {
                "event": "CONTRADICT_DOWNGRADE",
                "packet_id": target.id,
                "detail": {
                    "by": refuter.id,
                    "factor": round(factor, 12),
                    "conf_base_before": round(base_before, 12),
                    "conf_base_after": round(new_base, 12),
                    "r_lsh_before": r_before,
                    "r_lsh_after": r_after,
                    "formula_version": FORMULA_VERSION,
                    "ts": now,
                },
            }
        ]

        new_c_eff = effective_conf(
            new_base, now, target.last_verified_at, epi_t.half_life
        )
        if new_c_eff < DEAD_CONF_THRESHOLD:
            events.append(
                {
                    "event": "TARGET_METABOLIZED",
                    "packet_id": target.id,
                    "detail": {
                        "conf_eff": round(new_c_eff, 12),
                        "threshold": DEAD_CONF_THRESHOLD,
                        "ts": now,
                    },
                }
            )

        payload = dict(
            base_record,
            decision=DECISION_DOWNGRADED,
            reason="QB_APPLIED",
            ind=ind,
            ind_reason=ind_reason,
            w_state=w_state,
            factor=round(factor, 12),
            conf_base_after=round(new_base, 12),
            conf_eff_after=round(new_c_eff, 12),
            r_lsh_after=r_after,
        )
        entry = self._record(payload, now)

        cascade_result = None
        cascade_event_names = []
        if self.cascade is not None:
            cascade_result = self.cascade.cascade(
                [target.id], now, reason="CONTRADICT_DOWNGRADE"
            )
            # cascade.py already persisted its own events in the same batch;
            # only expose their names here so the router does not double-write.
            cascade_event_names = [e["event"] for e in cascade_result["events"]]

        return {
            "decision": DECISION_DOWNGRADED,
            "flags": [],
            "events": events,
            "ledger_entry": entry,
            "target_mutated": True,
            "cascade": cascade_result,
            "cascade_event_names": cascade_event_names,
        }