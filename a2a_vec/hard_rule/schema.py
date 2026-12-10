"""M4a T2-2 硬规则层数据结构（锁死基准 v1.0）。

实现依据（唯一）：
  - ``A2A-VEC/M4a_任务卡_20261204.md`` §3（sha256 8701af3f…）
  - ``A2A-VEC/M4a_覆盖矩阵_20261204.md`` §4.2/§4.3（sha256 30091ab7…）

五条硬约束在本模块内逐条落盘：

1. 精确类型：一律 ``type(v) is TYPES[kind]``，不用 ``isinstance``；``bool``/``int``
   双向互拒（``type(True) is bool``、``type(1) is int``）。
2. 范围 ≠ 输出：``ScopeRef`` 只接受四个声明字段；``HardRule.scope_schema`` 是适用范围
   映射，键落入任务输出黑名单即拒（``SCHEMA_SCOPE_OUTPUT_LEAK``）。
3. 时间缺省退化：``observed_at``/``recorded_at`` 缺省按 ``valid_from`` 退化，
   不改变 ``valid_from``/``valid_until``。
4. 冲突与终态：``conflict_with`` 非空 ⇒ ``status`` 只能 ``FROZEN``；``REVOKED`` 为终态。
5. 失败统一：所有拒绝抛 ``HardRuleError(code)``，不返回半有效对象。

断言编号唯一来源＝``RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv``；
三元组 ``(contract, assertion, question)`` 唯一，``A1/D1`` 跨 Q01/Q03/Q07 三次实例化
不是重复编号，不按 ``(contract, assertion)`` 二元组去重。
"""

from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass, field, replace
from enum import Enum
from types import MappingProxyType
from typing import Any, Dict, List, Mapping, Optional, Tuple

__all__ = [
    "ASSERTION_METHOD_RE",
    "EVIDENCE_SOURCE_TYPES",
    "Evidence",
    "HardRule",
    "HardRuleError",
    "RuleKey",
    "RuleStatus",
    "ScopeRef",
    "TASK_OUTPUT_KEYS",
    "TYPES",
    "AssertionIndexRow",
    "check_type",
    "load_assertion_index",
]


# ---------------------------------------------------------------------------
# 5. 失败统一：唯一异常类型
# ---------------------------------------------------------------------------
class HardRuleError(Exception):
    """硬规则层唯一失败类型；``code`` 为稳定可机检的拒绝码。"""

    def __init__(self, code: str, detail: str = "") -> None:
        if type(code) is not str or not code:
            raise TypeError("HardRuleError.code must be a non-empty str")
        self.code = code
        self.detail = detail
        super().__init__("%s: %s" % (code, detail) if detail else code)


# ---------------------------------------------------------------------------
# 1. 精确类型表（唯一判定口径：type(v) is TYPES[kind]）
# ---------------------------------------------------------------------------
TYPES: Dict[str, type] = {
    "str": str,
    "int": int,
    "bool": bool,
    "tuple": tuple,
    "dict": dict,
}


def check_type(field_name: str, value: Any, kind: str) -> None:
    """严格类型校验：不接受子类、不接受跨型（含 bool/int 双向）。"""
    expected = TYPES[kind]
    if type(value) is not expected:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "%s must be exactly %s, got %s" % (field_name, kind, type(value).__name__),
        )


# ---------------------------------------------------------------------------
# 枚举与常量
# ---------------------------------------------------------------------------
class RuleStatus(Enum):
    ACTIVE = "ACTIVE"
    FROZEN = "FROZEN"
    REVOKED = "REVOKED"

    @property
    def is_terminal(self) -> bool:
        return self is RuleStatus.REVOKED


EVIDENCE_SOURCE_TYPES: Tuple[str, ...] = (
    "unittest_runner",
    "sealed_receipt",
    "human_signoff",
)

# 断言语义：test_{contract族}_{维度}_{题号}，来源 ASSERTION_INDEX.tsv 的 method 列
ASSERTION_METHOD_RE = re.compile(r"^test_A([1-3])_D([1-4])_Q(0[1-8])$")

# A 族 → 契约（锁死覆盖矩阵 §4.1）
_ASSERTION_FAMILY_TO_CONTRACT: Dict[str, str] = {
    "1": "RC-01",
    "2": "RC-02",
    "3": "RC-03",
}

_DOMAIN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$")
_CONTRACT_RE = re.compile(r"^RC-\d{2}$")
_CARRIER_RE = re.compile(r"^[A-Za-z0-9_./:-]{1,200}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# 任务实例输出不得进入 scope_schema（B3 负例 N-B3-03 的机检口径）
TASK_OUTPUT_KEYS = frozenset(
    {
        "line_count",
        "row_count",
        "rows",
        "output",
        "outputs",
        "result",
        "results",
        "diff",
        "delta",
        "amount",
        "observed_value",
        "task_output",
        "claim_rows",
        "exit_code_value",
    }
)


def _require_non_empty(field_name: str, value: str) -> None:
    check_type(field_name, value, "str")
    if not value or value != value.strip():
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "%s must be a non-empty trimmed str" % field_name
        )


def _parse_timestamp(field_name: str, value: str) -> _dt.datetime:
    check_type(field_name, value, "str")
    raw = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        return _dt.datetime.fromisoformat(raw)
    except ValueError as exc:  # 统一收敛为 HardRuleError
        raise HardRuleError(
            "SCHEMA_TIME_INVALID", "%s is not ISO-8601: %r (%s)" % (field_name, value, exc)
        ) from None


def _compare_timestamps(
    field_a: str, a: _dt.datetime, field_b: str, b: _dt.datetime
) -> int:
    """比较时间；naive/aware 混用时统一收敛为 HardRuleError。"""
    try:
        if a < b:
            return -1
        if a > b:
            return 1
        return 0
    except TypeError:
        raise HardRuleError(
            "SCHEMA_TIME_ORDER",
            "%s and %s mix naive/aware ISO-8601 forms" % (field_a, field_b),
        ) from None


def _validate_assertion_ids(field_name: str, ids: Tuple[str, ...]) -> None:
    check_type(field_name, ids, "tuple")
    if not ids:
        raise HardRuleError(
            "SCHEMA_ASSERTION_ID_INVALID", "%s must not be empty" % field_name
        )
    seen = set()
    for item in ids:
        check_type("%s[]" % field_name, item, "str")
        match = ASSERTION_METHOD_RE.match(item)
        if match is None:
            raise HardRuleError(
                "SCHEMA_ASSERTION_ID_INVALID",
                "%s contains %r, not an ASSERTION_INDEX method id" % (field_name, item),
            )
        if item in seen:
            raise HardRuleError(
                "SCHEMA_ASSERTION_ID_DUPLICATE",
                "%s repeats %r; 跨题复用不等于重复编号" % (field_name, item),
            )
        seen.add(item)


# ---------------------------------------------------------------------------
# 2. 范围 ≠ 输出：ScopeRef / RuleKey
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ScopeRef:
    """适用范围引用；只描述域、契约、载体形态与断言集合，不含任何任务输出。"""

    domain: str
    contract_id: str
    carrier_shape: Tuple[str, ...]
    assertion_ids: Tuple[str, ...]

    def __post_init__(self) -> None:
        _require_non_empty("ScopeRef.domain", self.domain)
        if _DOMAIN_RE.match(self.domain) is None:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "ScopeRef.domain has illegal chars: %r" % self.domain
            )

        _require_non_empty("ScopeRef.contract_id", self.contract_id)
        if _CONTRACT_RE.match(self.contract_id) is None:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID",
                "ScopeRef.contract_id must look like RC-01, got %r" % self.contract_id,
            )

        check_type("ScopeRef.carrier_shape", self.carrier_shape, "tuple")
        if not self.carrier_shape:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "ScopeRef.carrier_shape must not be empty"
            )
        for shape in self.carrier_shape:
            _require_non_empty("ScopeRef.carrier_shape[]", shape)
            if _CARRIER_RE.match(shape) is None:
                raise HardRuleError(
                    "SCHEMA_VALUE_INVALID",
                    "ScopeRef.carrier_shape entry has illegal chars: %r" % shape,
                )

        _validate_assertion_ids("ScopeRef.assertion_ids", self.assertion_ids)

        # 断言族必须与契约一致：A1↔RC-01、A2↔RC-02、A3↔RC-03
        for method in self.assertion_ids:
            family = ASSERTION_METHOD_RE.match(method).group(1)
            if _ASSERTION_FAMILY_TO_CONTRACT[family] != self.contract_id:
                raise HardRuleError(
                    "SCHEMA_ASSERTION_CONTRACT_MISMATCH",
                    "%s belongs to %s, not %s"
                    % (method, _ASSERTION_FAMILY_TO_CONTRACT[family], self.contract_id),
                )


@dataclass(frozen=True)
class RuleKey:
    """``{domain, claim, scope}`` 精确三元组；scope 只允许 ScopeRef。"""

    domain: str
    claim: str
    scope: ScopeRef

    def __post_init__(self) -> None:
        _require_non_empty("RuleKey.domain", self.domain)
        if _DOMAIN_RE.match(self.domain) is None:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "RuleKey.domain has illegal chars: %r" % self.domain
            )
        _require_non_empty("RuleKey.claim", self.claim)
        if type(self.scope) is not ScopeRef:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "RuleKey.scope must be exactly ScopeRef, got %s"
                % type(self.scope).__name__,
            )


# ---------------------------------------------------------------------------
# 5. 证据（只接受已注册的权威适配器类型）
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Evidence:
    """证据项；``source_type`` 只允许已注册的权威适配器（model_output 不存在）。

    与 ``HardRule`` 不同，Evidence 没有 ``valid_from``，因此观察/记录时间必须显式给出，
    不存在"缺省退化"的合法口径。
    """

    source_type: str
    source_sha256: str
    artifact_path: str
    assertion_ids: Tuple[str, ...]
    observed_at: str
    recorded_at: str

    def __post_init__(self) -> None:
        _require_non_empty("Evidence.source_type", self.source_type)
        if self.source_type not in EVIDENCE_SOURCE_TYPES:
            raise HardRuleError(
                "SCHEMA_SOURCE_TYPE_INVALID",
                "source_type %r not in %s（model_output 不存在）"
                % (self.source_type, list(EVIDENCE_SOURCE_TYPES)),
            )
        _require_non_empty("Evidence.source_sha256", self.source_sha256)
        if _SHA256_RE.match(self.source_sha256) is None:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID",
                "Evidence.source_sha256 must be 64 lowercase hex chars",
            )
        _require_non_empty("Evidence.artifact_path", self.artifact_path)
        _validate_assertion_ids("Evidence.assertion_ids", self.assertion_ids)

        observed = _parse_timestamp("Evidence.observed_at", self.observed_at)
        recorded = _parse_timestamp("Evidence.recorded_at", self.recorded_at)
        if _compare_timestamps(
            "Evidence.recorded_at", recorded, "Evidence.observed_at", observed
        ) < 0:
            raise HardRuleError(
                "SCHEMA_TIME_ORDER",
                "Evidence.recorded_at (%s) precedes observed_at (%s)"
                % (self.recorded_at, self.observed_at),
            )


# ---------------------------------------------------------------------------
# HardRule
# ---------------------------------------------------------------------------
def _validate_scope_schema(scope_schema: Mapping[str, Any]) -> Mapping[str, Any]:
    """scope_schema 是适用范围映射；出现任务实例输出即拒。

    通过校验后返回只读快照（MappingProxyType），构造完成后无法再把任务输出
    偷塞进适用范围，避免"半有效对象"在事后漂移。
    """
    if type(scope_schema) is not dict and type(scope_schema) is not MappingProxyType:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "HardRule.scope_schema must be exactly dict, got %s"
            % type(scope_schema).__name__,
        )
    if not scope_schema:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "HardRule.scope_schema must not be empty"
        )
    normalized: Dict[str, Any] = {}
    for key, value in scope_schema.items():
        _require_non_empty("HardRule.scope_schema key", key)
        if key in TASK_OUTPUT_KEYS or "claim.json" in key:
            raise HardRuleError(
                "SCHEMA_SCOPE_OUTPUT_LEAK",
                "scope_schema key %r is task output, not applicability" % key,
            )
        if type(value) is dict:
            raise HardRuleError(
                "SCHEMA_SCOPE_OUTPUT_LEAK",
                "scope_schema[%r] nests a mapping; applicability values must be scalar" % key,
            )
        if type(value) not in (str, int, bool, tuple) and value is not None:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "scope_schema[%r] must be str/int/bool/tuple/None, got %s"
                % (key, type(value).__name__),
            )
        if type(value) is tuple:
            for item in value:
                if type(item) not in (str, int, bool):
                    raise HardRuleError(
                        "SCHEMA_TYPE_MISMATCH",
                        "scope_schema[%r][] must be scalar, got %s"
                        % (key, type(item).__name__),
                    )
        normalized[key] = value
    return MappingProxyType(normalized)


@dataclass(frozen=True)
class HardRule:
    rule_key: RuleKey
    scope_schema: Mapping[str, Any]
    evidence: Evidence
    valid_from: str
    valid_until: Optional[str] = None
    observed_at: Optional[str] = None
    recorded_at: Optional[str] = None
    status: RuleStatus = RuleStatus.ACTIVE
    conflict_with: Tuple[RuleKey, ...] = field(default_factory=tuple)
    n_success: int = 0
    n_fail: int = 0

    def __post_init__(self) -> None:
        # 1/2. 成员类型严格
        if type(self.rule_key) is not RuleKey:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "HardRule.rule_key must be exactly RuleKey, got %s"
                % type(self.rule_key).__name__,
            )
        if type(self.evidence) is not Evidence:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "HardRule.evidence must be exactly Evidence, got %s"
                % type(self.evidence).__name__,
            )
        object.__setattr__(self, "scope_schema", _validate_scope_schema(self.scope_schema))

        # 3. 有效期与观察时间
        valid_from = _parse_timestamp("HardRule.valid_from", self.valid_from)
        valid_until = None
        if self.valid_until is not None:
            valid_until = _parse_timestamp("HardRule.valid_until", self.valid_until)
            if _compare_timestamps(
                "HardRule.valid_until", valid_until, "HardRule.valid_from", valid_from
            ) < 0:
                raise HardRuleError(
                    "SCHEMA_TIME_ORDER",
                    "valid_until (%s) precedes valid_from (%s)"
                    % (self.valid_until, self.valid_from),
                )
        resolved_observed = self.valid_from if self.observed_at is None else self.observed_at
        resolved_recorded = resolved_observed if self.recorded_at is None else self.recorded_at
        observed_dt = _parse_timestamp("HardRule.observed_at", resolved_observed)
        recorded_dt = _parse_timestamp("HardRule.recorded_at", resolved_recorded)
        if _compare_timestamps(
            "HardRule.recorded_at", recorded_dt, "HardRule.observed_at", observed_dt
        ) < 0:
            raise HardRuleError(
                "SCHEMA_TIME_ORDER",
                "recorded_at (%s) precedes observed_at (%s)"
                % (resolved_recorded, resolved_observed),
            )
        # 只补缺省，不动 valid_from / valid_until
        object.__setattr__(self, "observed_at", resolved_observed)
        object.__setattr__(self, "recorded_at", resolved_recorded)

        # 4. 冲突与终态
        if type(self.status) is not RuleStatus:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "HardRule.status must be RuleStatus, got %s" % type(self.status).__name__,
            )
        check_type("HardRule.conflict_with", self.conflict_with, "tuple")
        seen = set()
        for conflict in self.conflict_with:
            if type(conflict) is not RuleKey:
                raise HardRuleError(
                    "SCHEMA_TYPE_MISMATCH",
                    "conflict_with[] must be RuleKey, got %s" % type(conflict).__name__,
                )
            if conflict == self.rule_key:
                raise HardRuleError(
                    "SCHEMA_CONFLICT_SELF", "rule cannot conflict with itself"
                )
            if conflict in seen:
                raise HardRuleError(
                    "SCHEMA_CONFLICT_DUPLICATE", "conflict_with repeats %r" % (conflict,)
                )
            seen.add(conflict)
        if self.conflict_with and self.status is not RuleStatus.FROZEN:
            raise HardRuleError(
                "SCHEMA_CONFLICT_STATE",
                "conflict_with non-empty requires FROZEN, got %s" % self.status.value,
            )
        if self.status is RuleStatus.REVOKED and self.conflict_with:
            raise HardRuleError(
                "SCHEMA_CONFLICT_STATE",
                "REVOKED is terminal and must not carry conflict_with",
            )

        # 计数：int 一律拒 bool
        check_type("HardRule.n_success", self.n_success, "int")
        check_type("HardRule.n_fail", self.n_fail, "int")
        if self.n_success < 0 or self.n_fail < 0:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "n_success/n_fail must be >= 0"
            )

    # -- 状态迁移：REVOKED 为终态 -------------------------------------------
    def transition_to(self, new_status: RuleStatus) -> "HardRule":
        """返回迁移后的新对象；REVOKED 只能停在 REVOKED。"""
        if type(new_status) is not RuleStatus:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "new_status must be RuleStatus, got %s" % type(new_status).__name__,
            )
        if self.status is RuleStatus.REVOKED and new_status is not RuleStatus.REVOKED:
            raise HardRuleError(
                "SCHEMA_TERMINAL_STATE", "REVOKED is terminal; cannot become %s" % new_status.value
            )
        return replace(self, status=new_status)


# ---------------------------------------------------------------------------
# 断言编号来源纪律：只读 TSV，不 import 换骨架线模块
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AssertionIndexRow:
    question: str
    contract: str
    assertion: str
    method: str


_EXPECTED_INDEX_HEADER: Tuple[str, ...] = ("question", "contract", "assertion", "method")
_EXPECTED_INDEX_ROWS = 30


def load_assertion_index(path: str) -> Tuple[AssertionIndexRow, ...]:
    """读取 ``ASSERTION_INDEX.tsv``（30 行，三元组唯一）。

    该函数只做只读解析与结构校验，不 import 换骨架线模块，也不写任何文件。
    """
    _require_non_empty("assertion_index.path", path)
    rows: List[AssertionIndexRow] = []
    with open(path, "r", encoding="utf-8") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        if tuple(header) != _EXPECTED_INDEX_HEADER:
            raise HardRuleError(
                "SCHEMA_INDEX_HEADER_INVALID",
                "expected %s, got %s" % (list(_EXPECTED_INDEX_HEADER), header),
            )
        for lineno, line in enumerate(handle, start=2):
            line = line.rstrip("\n")
            if not line:
                continue
            cells = line.split("\t")
            if len(cells) != 4:
                raise HardRuleError(
                    "SCHEMA_INDEX_ROW_INVALID",
                    "line %d has %d cells, expected 4" % (lineno, len(cells)),
                )
            row = AssertionIndexRow(*cells)
            expected_method = "test_%s_%s_%s" % (
                row.contract,
                row.assertion,
                row.question,
            )
            if row.method != expected_method:
                raise HardRuleError(
                    "SCHEMA_INDEX_ROW_INVALID",
                    "line %d method %r != %r" % (lineno, row.method, expected_method),
                )
            if ASSERTION_METHOD_RE.match(row.method) is None:
                raise HardRuleError(
                    "SCHEMA_INDEX_ROW_INVALID",
                    "line %d method %r is not test_A*_D*_Q*" % (lineno, row.method),
                )
            rows.append(row)

    if len(rows) != _EXPECTED_INDEX_ROWS:
        raise HardRuleError(
            "SCHEMA_INDEX_ROW_COUNT",
            "expected %d rows, got %d" % (_EXPECTED_INDEX_ROWS, len(rows)),
        )
    triples = [(row.contract, row.assertion, row.question) for row in rows]
    if len(set(triples)) != len(triples):
        raise HardRuleError(
            "SCHEMA_INDEX_TRIPLE_DUPLICATE", "(contract, assertion, question) must be unique"
        )
    return tuple(rows)
