"""核心受理服务。"""
from .ledger import CoreLedger
from .models import CoreRecord


def accept_case(ledger: CoreLedger, tenant_scope: str, case_key: str,
                payload: dict) -> CoreRecord:
    record = CoreRecord(
        tenant_scope=tenant_scope,
        case_key=case_key,
        record_state="accepted",
        edge_projection="pending",
        payload=dict(payload),
    )
    return ledger.add(record)
