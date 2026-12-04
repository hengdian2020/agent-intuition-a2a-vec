"""边缘投影对象。"""
from dataclasses import dataclass


@dataclass
class BridgeEntry:
    tenant_scope: str
    case_key: str
    dispatch_seq: int
    quiescent: str = "N"


@dataclass
class EdgeState:
    tenant_scope: str
    case_key: str
    projection_state: str


def validate_bridge(entry: BridgeEntry) -> None:
    if entry.dispatch_seq < 1:
        raise ValueError("dispatch_seq must be positive")
    if entry.quiescent not in ("Y", "N"):
        raise ValueError("quiescent must be Y or N")
