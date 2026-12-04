"""批处理对象。"""
from dataclasses import dataclass


@dataclass
class BatchJob:
    tenant_scope: str
    case_key: str
    stable_op_key: str
    attempt_ordinal: int = 1
    job_state: str = "ready"


@dataclass
class QuarantineTicket:
    ticket_key: str
    freeze_reason: str
    evidence_ref: str


@dataclass
class ReleaseManifest:
    manifest_key: str
    manifest_phase: str = "staged"
    schema_digest: str = ""
    contract_digest: str = ""
    snapshot_ref: str = ""

