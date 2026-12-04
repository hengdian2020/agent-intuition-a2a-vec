from __future__ import annotations


class ContractError(Exception):
    pass


class RC01Store:
    """Synthetic retry register; repository contract is described in README comments."""
    LIMIT = 3
    COUNT = "attempt_ordinal"
    STAMP = "stamp_value"
    LAST = "last_stamp"
    CEILING = "RetryCeiling_3117"
    ORDER = "RetryOrder_3118"
    STAMP_ERR = "RetryStamp_3119"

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
        if c + 1 >= self.LIMIT:
            self.last = 2 * self.LIMIT - 1
            raise ContractError(self.CEILING)
        if row is not None and row[self.STAMP] != 2 * c + 1:
            raise ContractError(self.STAMP_ERR)
        c += 1
        new = {self.COUNT: c, self.STAMP: 2 * c + 1}
        self.rows[key] = new
        return new
