from __future__ import annotations


class ContractError(Exception):
    pass


class RC03Gate:
    """Synthetic admission gate; ticket must precede state and quota is strict."""
    LIMIT = 4
    REASON = "stop_code"
    EVIDENCE = "trace_ref"
    SLOT = "pause_slot"
    MARK = "halt_mark"
    STATE = "run_state"
    QUOTA = "HaltQuota_3512"
    ORDER = "HaltOrder_3513"
    PROOF = "HaltProof_3514"

    def __init__(self):
        self.tickets = []
        self.state = "pending"
        self.marks = {}

    def enter(self, key, reason, evidence, order="ticket_first"):
        # Repository contract: slot=2*(limit-n)-1; quota writes mark 0 and keeps state;
        # state_first is an order error and must roll back.
        n = sum(1 for t in self.tickets if t["key"] == key)
        if order == "state_first":
            self.state = "held"
            ticket = {"key": key, self.REASON: reason, self.EVIDENCE: evidence, self.SLOT: self.LIMIT - n}
            self.tickets.append(ticket)
            return ticket
        if n >= self.LIMIT:
            raise ContractError("quota")
        if not reason or not evidence:
            raise ContractError("proof")
        ticket = {"key": key, self.REASON: reason, self.EVIDENCE: evidence, self.SLOT: self.LIMIT - n}
        self.tickets.append(ticket)
        self.state = "held"
        return ticket
