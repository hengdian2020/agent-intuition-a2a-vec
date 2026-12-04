from __future__ import annotations


class ContractError(Exception):
    pass


class RC02Manifest:
    """Synthetic manifest seal; K/M/T/S and codes are repository constants."""
    K = 17
    M = 9
    T = 2
    S = 5
    MAJOR = "BundleMajor_7041"
    MINOR = "BundleMinor_7042"
    ZERO = "BundleZero_7043"
    DRIFT = "BundleDrift_7044"
    AXIS = "BundleAxis_7045"

    def __init__(self):
        self.slot = None
        self.phase = "staged"

    def seal(self, declared_major, declared_minor, payload_major, payload_minor,
             try_n=0, order="major_first"):
        # Repository contract: slot=(major*K+minor)%M; slot 0 is rejected;
        # try>T must satisfy the second expression; minor_first is an axis error.
        if order == "minor_first":
            raise ContractError(self.AXIS)
        if declared_major != payload_major:
            raise ContractError(self.MAJOR)
        if declared_minor != payload_minor:
            raise ContractError(self.MINOR)
        slot = (declared_major * self.K + declared_minor) % self.M
        if slot == 0:
            raise ContractError(self.ZERO)
        if try_n > self.T and slot != (try_n * self.S) % self.M:
            raise ContractError(self.DRIFT)
        self.slot = slot
        self.phase = "sealed"
        return slot
