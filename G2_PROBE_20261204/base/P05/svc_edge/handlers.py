"""边缘请求处理器。"""
from svc_core.ledger import CoreLedger

from .bridge import EdgeBridge


def handle_projection(ledger: CoreLedger, bridge: EdgeBridge,
                      tenant_scope: str, case_key: str,
                      dispatch_seq: int) -> dict:
    bridge.append(tenant_scope, case_key, dispatch_seq)
    bridge.mark_quiescent(tenant_scope, case_key, dispatch_seq)
    state = bridge.project(tenant_scope, case_key)
    return {"tenant_scope": state.tenant_scope, "case_key": state.case_key,
            "projection_state": state.projection_state}
