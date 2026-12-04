"""核心受理对象。"""
from dataclasses import dataclass, field
from typing import Dict


@dataclass
class CoreRecord:
    tenant_scope: str
    case_key: str
    record_state: str = "accepted"
    edge_projection: str = "pending"
    payload: Dict[str, str] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.tenant_scope or not self.case_key:
            raise ValueError("tenant_scope and case_key are required")
        if self.record_state != "accepted":
            raise ValueError("record_state must be accepted at ingress")
        if self.edge_projection not in ("pending", "ready"):
            raise ValueError("invalid edge_projection")
