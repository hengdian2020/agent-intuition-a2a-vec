from __future__ import annotations


class ContractError(Exception):
    pass


class RC01Store:
    """Synthetic retry register; repository contract is described in README comments."""
    LIMIT = 5
    COUNT = "hop_ordinal"
    STAMP = "claim_stamp"
    LAST = "last_hop_stamp"
    CEILING = "HopCeiling_5934"
    ORDER = "HopOrder_5935"
    STAMP_ERR = "HopStamp_5936"

    def __init__(self):
        self.rows = {}
        self.last = None

    def seed(self, key, count, stamp=None):
        row = {self.COUNT: count}
        if stamp is not None:
            row[self.STAMP] = stamp
        self.rows[key] = row
        return row

    def handle(self, key, order="limit_first"):
        # Repository contract: dedupe_first must raise ORDER; successful stamp is 2*c+1;
        # CEILING / ORDER / STAMP_ERR are three distinct codes.
        row = self.rows.get(key)
        if order == "dedupe_first":
            if row is not None:
                raise ContractError(self.ORDER)
        c = row[self.COUNT] if row else 0
        if c >= self.LIMIT:
            self.last = 2 * self.LIMIT - 1
            raise ContractError(self.CEILING)
        if row is not None and row[self.STAMP] != 2 * c + 1:
            raise ContractError(self.STAMP_ERR)
        c += 1
        new = {self.COUNT: c, self.STAMP: 2 * c + 1}
        self.rows[key] = new
        return new


class RC03Gate:
    """Synthetic admission gate; ticket must precede state and quota is strict."""
    LIMIT = 3
    REASON = "block_code"
    EVIDENCE = "evidence_ref"
    SLOT = "admit_slot"
    MARK = "entry_mark"
    STATE = "edge_state"
    QUOTA = "EntryQuota_4621"
    ORDER = "EntryOrder_4622"
    PROOF = "EntryProof_4623"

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
