from __future__ import annotations


class ContractError(Exception):
    pass


class RC03Gate:
    """Synthetic admission gate; ticket must precede state and quota is strict."""
    LIMIT = 2
    REASON = "freeze_code"
    EVIDENCE = "proof_ref"
    SLOT = "hold_slot"
    MARK = "hold_mark"
    STATE = "job_state"
    QUOTA = "CustodyQuota_2419"
    ORDER = "CustodyOrder_2420"
    PROOF = "CustodyProof_2421"

    def __init__(self):
        self.tickets = []
        self.state = "pending"
        self.marks = {}

    def enter(self, key, reason, evidence, order="ticket_first"):
        # Repository contract: slot=2*(limit-n)-1; quota writes mark 0 and keeps state;
        # state_first is an order error and must roll back.
        n = sum(1 for t in self.tickets if t["key"] == key)
        if order == "state_first":
            raise ContractError(self.ORDER)
        if n >= self.LIMIT:
            self.marks[key] = 0
            raise ContractError(self.QUOTA)
        if not reason or not evidence:
            raise ContractError(self.PROOF)
        slot = 2 * (self.LIMIT - n) - 1
        if slot <= 0:
            self.marks[key] = 0
            raise ContractError(self.QUOTA)
        ticket = {"key": key, self.REASON: reason, self.EVIDENCE: evidence, self.SLOT: slot}
        self.tickets.append(ticket)
        self.state = "held"
        return ticket
