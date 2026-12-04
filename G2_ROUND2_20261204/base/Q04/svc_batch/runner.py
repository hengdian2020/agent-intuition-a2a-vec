"""批处理执行器。"""
from svc_core.ledger import CoreLedger
from svc_edge.bridge import EdgeBridge

from .models import BatchJob, QuarantineTicket
from .registry import ReplayRegistry


class BatchRunner:
    def __init__(self, ledger: CoreLedger, bridge: EdgeBridge,
                 registry: ReplayRegistry) -> None:
        self.ledger = ledger
        self.bridge = bridge
        self.registry = registry
        self.tickets = {}

    def hold_with_ticket(self, job: BatchJob, ticket: QuarantineTicket) -> None:
        if job.job_state != "ready":
            raise ValueError("only ready jobs can be held")
        self.tickets[ticket.ticket_key] = ticket
        job.job_state = "held"
        if not ticket.freeze_reason or not ticket.evidence_ref:
            raise ValueError("ticket requires reason and evidence")

    def record_failure(self, job: BatchJob, failure_class: str) -> None:
        if failure_class == "transport":
            if job.attempt_ordinal >= 3:
                raise ValueError("attempt limit reached")
            job.attempt_ordinal += 1
        elif failure_class == "contract":
            return
        else:
            raise ValueError("unknown failure_class")

    def run_once(self, job: BatchJob, payload: dict) -> dict:
        if job.job_state != "ready":
            raise ValueError("job is not ready")
        self.registry.register(job)
        core = self.ledger.add(self._core_record(job, payload))
        self.bridge.append(job.tenant_scope, job.case_key, job.attempt_ordinal)
        self.bridge.mark_quiescent(job.tenant_scope, job.case_key,
                                   job.attempt_ordinal)
        state = self.bridge.project(job.tenant_scope, job.case_key)
        job.job_state = "done"
        return {"core": core.case_key, "projection": state.projection_state}

    @staticmethod
    def _core_record(job: BatchJob, payload: dict):
        from svc_core.models import CoreRecord
        return CoreRecord(job.tenant_scope, job.case_key,
                          payload=dict(payload))
