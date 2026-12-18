"""A2A-VEC v1.0.2-Final Schema definitions (Python 3.9.6 pure dataclasses)."""

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

LSH_HEX_RE = re.compile(r"^0x[0-9A-Fa-f]{16}$")

VALID_REL_OPS = ("ASSERT", "UPDATE", "CONTRADICT", "DERIVE")
VALID_ACT_OPS = ("CONSTRAINT", "FACT", "QUERY", "EXEC")
VALID_POLARITIES = ("POS", "NEG", "NEUTRAL")
VALID_ANCHOR_KINDS = ("TOOL_RUN", "API_MEASURE", "COMPILER", "MODEL")
VALID_PACKET_STATUSES = ("ACTIVE", "SUSPENDED", "FROZEN", "SUPERSEDED", "COLD")


def canonical_data_hash(data: Dict[str, Any]) -> str:
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def canonical_assertion_hash(assertion: str) -> str:
    from a2a_vec.simhash import normalize_text

    return hashlib.sha256(normalize_text(assertion).encode("utf-8")).hexdigest()[:16]


@dataclass
class SemHeader:
    domain: Tuple[int, int]
    lsh: str

    def __post_init__(self) -> None:
        if type(self.domain) is not tuple or len(self.domain) != 2 or not all(type(x) is int for x in self.domain):
            raise ValueError(f"domain must be (int, int), got {self.domain!r}")
        if type(self.lsh) is not str or not LSH_HEX_RE.fullmatch(self.lsh):
            raise ValueError(f"Invalid 64-bit LSH hex: {self.lsh!r}")
        self.lsh = "0x" + self.lsh[2:].upper()


@dataclass
class EpiHeader:
    conf: float
    ttl: int = 86400
    half_life: int = 21600
    max_lifetime: int = 604800
    r_lsh: int = 10
    state_eff: int = 1
    state_claimed: Optional[int] = None

    def __post_init__(self) -> None:
        if any(type(v) is not int for v in (self.ttl, self.half_life, self.max_lifetime, self.r_lsh, self.state_eff)):
            raise ValueError("lifetime, radius and state must be integers")
        if self.state_claimed is not None and (type(self.state_claimed) is not int or self.state_claimed not in range(4)):
            raise ValueError("invalid claimed state")
        if type(self.conf) not in (int, float) or not (0.0 <= self.conf <= 1.0):
            raise ValueError(f"conf must be in [0.0, 1.0], got {self.conf}")
        if self.half_life <= 0 or self.ttl <= 0 or self.max_lifetime <= 0:
            raise ValueError("ttl, half_life, and max_lifetime must be > 0")
        # E3-a: Reachability invariant max_lifetime >= ttl >= 2 * half_life
        if self.ttl < 2 * self.half_life:
            raise ValueError(
                f"E3-a violation: ttl ({self.ttl}) must be >= 2 * half_life ({2 * self.half_life})"
            )
        if self.max_lifetime < self.ttl:
            raise ValueError(
                f"E3-a violation: max_lifetime ({self.max_lifetime}) must be >= ttl ({self.ttl})"
            )
        if not (0 <= self.r_lsh <= 64):
            raise ValueError(f"r_lsh must be in [0, 64], got {self.r_lsh}")
        if self.state_eff not in (0, 1, 2, 3):
            raise ValueError(f"state_eff must be in {{0,1,2,3}}, got {self.state_eff}")


@dataclass
class RelHeader:
    op: str
    refs: List[str] = field(default_factory=list)
    target_id: Optional[str] = None

    def __post_init__(self) -> None:
        if self.op not in VALID_REL_OPS:
            raise ValueError(f"Invalid rel.op: {self.op!r}")
        if len(self.refs) > 8:
            raise ValueError("DERIVE closure / refs depth must be <= 8 (E1)")


@dataclass
class ActHeader:
    op_code: str
    prio: int = 5

    def __post_init__(self) -> None:
        if self.op_code not in VALID_ACT_OPS:
            raise ValueError(f"Invalid act.op_code: {self.op_code!r}")
        if type(self.prio) is not int or not (0 <= self.prio <= 10):
            raise ValueError(f"prio must be in [0, 10], got {self.prio}")


@dataclass
class VecHeader:
    sem: SemHeader
    epi: EpiHeader
    rel: RelHeader
    act: ActHeader


@dataclass
class Receipt:
    run_id: str
    engine_id: str
    engine_sha256: str
    argv_sha256: str
    exit_code: int
    output_sha256: str
    claim_key: str
    started_at: int
    finished_at: int
    principal: str = "default_principal"
    artifact_root_writable_by_agent: bool = False


@dataclass
class Anchor:
    kind: str
    uri: str
    sha256: str
    principal: str = "default_principal"
    receipt: Optional[Receipt] = None

    def __post_init__(self) -> None:
        if self.kind not in VALID_ANCHOR_KINDS:
            raise ValueError(f"Invalid anchor kind: {self.kind!r}")


@dataclass
class Payload:
    assertion: str
    claim_key: Optional[str] = None
    polarity: str = "POS"
    data: Optional[Dict[str, Any]] = None
    uri: Optional[str] = None

    def __post_init__(self) -> None:
        if self.polarity not in VALID_POLARITIES:
            raise ValueError(f"Invalid polarity: {self.polarity!r}")
        if not self.assertion.strip():
            raise ValueError("payload.assertion cannot be empty")
        if self.claim_key is None and self.data is not None:
            self.claim_key = f"data:{canonical_data_hash(self.data)}"


@dataclass
class A2AVecPacket:
    id: str
    src: str
    vec_header: VecHeader
    payload: Payload
    ts: int
    created_at: int
    last_verified_at: int
    anchors: List[Anchor] = field(default_factory=list)
    status: str = "ACTIVE"
    superseded_by: Optional[str] = None
    n_independent: int = 0
    proto: str = "A2A-VEC/0.1"

    def __post_init__(self) -> None:
        # E4-a: CONSTRAINT must carry explicit claim_key
        if self.vec_header.act.op_code == "CONSTRAINT" and not self.payload.claim_key:
            raise ValueError("E4-a violation: CONSTRAINT packet requires payload.claim_key")
        if self.status not in VALID_PACKET_STATUSES:
            raise ValueError(f"Invalid packet status: {self.status!r}")
