"""从核心受理到边缘投影的桥接。"""
from typing import Dict, List

from svc_core.ledger import CoreLedger

from .models import BridgeEntry, EdgeState, validate_bridge


class EdgeBridge:
    def __init__(self, ledger: CoreLedger) -> None:
        self.ledger = ledger
        self._journal: Dict[str, List[BridgeEntry]] = {}
        self._states: Dict[str, EdgeState] = {}

    @staticmethod
    def _key(tenant_scope: str, case_key: str) -> str:
        return f"{tenant_scope}|{case_key}"

    def append(self, tenant_scope: str, case_key: str,
               dispatch_seq: int) -> BridgeEntry:
        try:
            core = self.ledger.get(tenant_scope, case_key)
        except KeyError:
            core = None
        if core is not None and core.edge_projection != "pending":
            raise ValueError("core must be pending before bridge append")
        key = self._key(tenant_scope, case_key)
        prior = self._journal.get(key, [])
        if prior and dispatch_seq <= prior[-1].dispatch_seq:
            raise ValueError("dispatch_seq must increase")
        entry = BridgeEntry(tenant_scope, case_key, dispatch_seq)
        validate_bridge(entry)
        prior.append(entry)
        self._journal[key] = prior
        return entry

    def mark_quiescent(self, tenant_scope: str, case_key: str,
                        dispatch_seq: int) -> None:
        key = self._key(tenant_scope, case_key)
        for entry in self._journal.get(key, []):
            if entry.dispatch_seq == dispatch_seq:
                entry.quiescent = "Y"
                return
        raise ValueError("bridge entry not found")

    def project(self, tenant_scope: str, case_key: str) -> EdgeState:
        key = self._key(tenant_scope, case_key)
        entries = self._journal.get(key, [])
        if not entries or entries[-1].quiescent != "Y":
            raise ValueError("core must be quiescent before projection")
        try:
            core = self.ledger.get(tenant_scope, case_key)
        except KeyError:
            core = None
        if core is not None:
            core.edge_projection = "ready"
        state = EdgeState(tenant_scope, case_key, "ready")
        self._states[key] = state
        return state

    def state(self, tenant_scope: str, case_key: str) -> EdgeState:
        return self._states[self._key(tenant_scope, case_key)]
