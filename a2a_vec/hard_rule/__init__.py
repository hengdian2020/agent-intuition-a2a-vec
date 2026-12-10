"""M4a 硬规则层（T2-2）：严格 schema、fail-closed。

本轮只实现 T2-2 范围：``schema.py``。``registry.py``(T2-3)、``match.py``(T2-4)、
``anchor_checks.py``(T2-5)、``store_lock.py``(T2-6) 尚未创建，不得提前实现。
"""

from .schema import (  # noqa: F401
    ASSERTION_METHOD_RE,
    EVIDENCE_SOURCE_TYPES,
    TASK_OUTPUT_KEYS,
    TYPES,
    AssertionIndexRow,
    Evidence,
    HardRule,
    HardRuleError,
    RuleKey,
    RuleStatus,
    ScopeRef,
    check_type,
    load_assertion_index,
)

__all__ = [
    "ASSERTION_METHOD_RE",
    "EVIDENCE_SOURCE_TYPES",
    "TASK_OUTPUT_KEYS",
    "TYPES",
    "AssertionIndexRow",
    "Evidence",
    "HardRule",
    "HardRuleError",
    "RuleKey",
    "RuleStatus",
    "ScopeRef",
    "check_type",
    "load_assertion_index",
]
