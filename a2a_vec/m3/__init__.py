"""A2A-VEC M3: seven-metric calculator, 5% shadow auditing, and sha256 integrity gate."""

from a2a_vec.m3.metrics import (  # noqa: F401
    EvalRecord,
    MetricsRefused,
    compute_metrics,
)
from a2a_vec.m3.record_loader import RecordLoadError, load_eval_records  # noqa: F401
from a2a_vec.m3.shadow_audit import ShadowAuditError, ShadowAuditor  # noqa: F401
from a2a_vec.m3.integrity import (  # noqa: F401
    IntegrityError,
    sha256_file,
    verify_baseline_registry,
    verify_dependencies,
)

__all__ = [
    "EvalRecord",
    "MetricsRefused",
    "compute_metrics",
    "RecordLoadError",
    "load_eval_records",
    "ShadowAuditError",
    "ShadowAuditor",
    "IntegrityError",
    "sha256_file",
    "verify_baseline_registry",
    "verify_dependencies",
]
