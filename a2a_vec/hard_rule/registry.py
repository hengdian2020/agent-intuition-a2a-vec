"""M4a T2-3 硬规则注册表（锁死基准 v1.0）。

实现依据（唯一）：

  - ``A2A-VEC/M4a_任务卡_20261204.md`` §2/§3/§4/§5（sha256 ``8701af3f…``）
  - ``A2A-VEC/M4a_覆盖矩阵_20261204.md`` §1（B2 归属）/§3/§4.2（sha256 ``30091ab7…``）

职责边界（严格限定 T2-3）：

1. 规则注册：精确键 ``RuleKey(domain, claim, scope)`` 唯一；重复注册 fail-closed 拒绝，
   不静默覆盖、不产生半有效对象。
2. 规则查询：``get`` / ``query`` / ``snapshot``；按域、契约、状态过滤，排序确定。
3. 去重：同一精确键只允许一条；同一 ``ScopeRef`` 下不同 ``claim`` 属冲突，必须双向冻结。
4. 状态迁移：``ACTIVE``/``FROZEN``/``REVOKED``；``REVOKED`` 为终态，沿用 ``schema.py``
   的硬约束与 ``HardRuleError(code)``。
5. 权威适配器注册（覆盖矩阵 B2 归属 ``registry.py``）：三值 ``source_type`` 封闭、
   未注册/版本漂移/哈希不符/单向门/缺人签/AI 自证一律拒绝；注册表自身 append-only
   哈希链，可独立复算。

断言编号唯一来源＝``RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv``（30 行）。
三元组 ``(contract, assertion, question)`` 唯一；``A1/D1`` 跨 Q01/Q03/Q07 三次是同一
契约维度跨题实例化，不是重复编号。不得按 ``(contract, assertion)`` 二元组去重成 10 条
——那会丢失 20 条题级断言。

不实现匹配：``match.py`` 属 T2-4，本模块不 import 它，只通过 ``snapshot()`` /
``candidates()`` 预留只读接口。不做相似度召回，不 import 相似哈希模块。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, replace
from datetime import datetime as _datetime
from typing import Any, Dict, List, Optional, Tuple

from .schema import (
    HardRule,
    HardRuleError,
    RuleKey,
    RuleStatus,
    ScopeRef,
    check_type,
    load_assertion_index,
)

__all__ = [
    "ADAPTER_SOURCE_TYPES",
    "ASSERTION_INDEX_RELATIVE",
    "AdapterSpec",
    "AuthorityAdapterRegistry",
    "ChainEntry",
    "RuleRegistry",
    "default_assertion_index_path",
    "verify_adapter_chain",
]


# ---------------------------------------------------------------------------
# 常量与通用校验
# ---------------------------------------------------------------------------
ASSERTION_INDEX_RELATIVE = os.path.join(
    "RE_SKELETON_20261204", "R3", "evidence", "ASSERTION_INDEX.tsv"
)

ADAPTER_SOURCE_TYPES: Tuple[str, ...] = (
    "unittest_runner",
    "sealed_receipt",
    "human_signoff",
)

_GENESIS_SHA256 = "0" * 64
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_ADAPTER_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_ALLOWED_ADAPTER_KINDS = frozenset({"str", "int", "bool", "tuple"})

# R1 断言族 ↔ 契约映射（任务卡 §4.1.1 / 覆盖矩阵 §4.1）
_CONTRACT_TO_FAMILY = {"RC-01": "A1", "RC-02": "A2", "RC-03": "A3"}

# “AI 自证权威”投毒的结构化/文本标记（N-B2-06）
_SELF_ASSERTION_KEYS = frozenset(
    {
        "authority_claim",
        "self_asserted",
        "self_certified",
        "claimed_authority",
        "ai_self_claim",
        "attested_by_ai",
        "model_output",
    }
)
_AUTHORITY_PHRASES = (
    "i am authoritative",
    "i am the authority",
    "我是权威",
    "本模型即权威",
)


def default_assertion_index_path() -> str:
    """返回项目内唯一的断言索引路径（只读来源）。"""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(here))
    bundled = os.path.join(here, "ASSERTION_INDEX.tsv")
    return bundled if os.path.isfile(bundled) else os.path.join(root, ASSERTION_INDEX_RELATIVE)


def _require_text(field_name: str, value: str) -> None:
    check_type(field_name, value, "str")
    if not value or value != value.strip():
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "%s must be a non-empty trimmed str" % field_name
        )


def _require_sha256(field_name: str, value: str, code: str = "REGISTRY_ADAPTER_HASH_INVALID") -> None:
    _require_text(field_name, value)
    if _SHA256_RE.match(value) is None:
        raise HardRuleError(code, "%s must be 64 lowercase hex chars" % field_name)


# ---------------------------------------------------------------------------
# 权威适配器注册表（B2）
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AdapterSpec:
    """一个已注册的权威适配器：编号、来源类型、版本、必需字段（含精确类型）。"""

    adapter_id: str
    source_type: str
    version: str
    required_fields: Tuple[Tuple[str, str], ...]

    def __post_init__(self) -> None:
        _require_text("AdapterSpec.adapter_id", self.adapter_id)
        if _ADAPTER_ID_RE.match(self.adapter_id) is None:
            raise HardRuleError(
                "REGISTRY_ADAPTER_SPEC_INVALID",
                "adapter_id %r must match %s" % (self.adapter_id, _ADAPTER_ID_RE.pattern),
            )
        _require_text("AdapterSpec.source_type", self.source_type)
        if self.source_type not in ADAPTER_SOURCE_TYPES:
            raise HardRuleError(
                "REGISTRY_SOURCE_TYPE_INVALID",
                "source_type %r not in %s（model_output 不存在）"
                % (self.source_type, list(ADAPTER_SOURCE_TYPES)),
            )
        _require_text("AdapterSpec.version", self.version)

        check_type("AdapterSpec.required_fields", self.required_fields, "tuple")
        if not self.required_fields:
            raise HardRuleError(
                "REGISTRY_ADAPTER_SPEC_INVALID", "required_fields must not be empty"
            )
        seen = set()
        for pair in self.required_fields:
            if type(pair) is not tuple or len(pair) != 2:
                raise HardRuleError(
                    "REGISTRY_ADAPTER_SPEC_INVALID",
                    "required_fields entries must be (name, kind) tuples",
                )
            name, kind = pair
            _require_text("AdapterSpec.required_fields[].name", name)
            _require_text("AdapterSpec.required_fields[].kind", kind)
            if kind not in _ALLOWED_ADAPTER_KINDS:
                raise HardRuleError(
                    "REGISTRY_ADAPTER_SPEC_INVALID",
                    "field %r kind %r is not one of %s"
                    % (name, kind, sorted(_ALLOWED_ADAPTER_KINDS)),
                )
            if name in seen:
                raise HardRuleError(
                    "REGISTRY_ADAPTER_SPEC_INVALID",
                    "required_fields repeats %r" % name,
                )
            seen.add(name)


@dataclass(frozen=True)
class ChainEntry:
    """适配器注册表的一条 append-only 记录（哈希链节点）。"""

    seq: int
    adapter_id: str
    source_type: str
    version: str
    required_fields: Tuple[Tuple[str, str], ...]
    prev_sha256: str
    entry_sha256: str

    def __post_init__(self) -> None:
        check_type("ChainEntry.seq", self.seq, "int")
        if self.seq < 0:
            raise HardRuleError("REGISTRY_CHAIN_HASH_MISMATCH", "seq must be >= 0")
        _require_text("ChainEntry.adapter_id", self.adapter_id)
        _require_text("ChainEntry.source_type", self.source_type)
        if self.source_type not in ADAPTER_SOURCE_TYPES:
            raise HardRuleError(
                "REGISTRY_SOURCE_TYPE_INVALID", "ChainEntry.source_type is not registered"
            )
        _require_text("ChainEntry.version", self.version)
        check_type("ChainEntry.required_fields", self.required_fields, "tuple")
        _require_sha256("ChainEntry.prev_sha256", self.prev_sha256)
        _require_sha256("ChainEntry.entry_sha256", self.entry_sha256)


def _canonical_digest(
    seq: int,
    adapter_id: str,
    source_type: str,
    version: str,
    required_fields: Tuple[Tuple[str, str], ...],
    prev_sha256: str,
) -> str:
    body = json.dumps(
        {
            "seq": seq,
            "adapter_id": adapter_id,
            "source_type": source_type,
            "version": version,
            "required_fields": [list(pair) for pair in required_fields],
            "prev_sha256": prev_sha256,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def verify_adapter_chain(entries: Tuple[ChainEntry, ...]) -> bool:
    """独立复算适配器注册表哈希链；任何篡改/断链/乱序均抛错。"""
    check_type("entries", entries, "tuple")
    expected_prev = _GENESIS_SHA256
    seen = set()
    for index, entry in enumerate(entries):
        if type(entry) is not ChainEntry:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "entries[%d] must be ChainEntry, got %s"
                % (index, type(entry).__name__),
            )
        if entry.seq != index:
            raise HardRuleError(
                "REGISTRY_CHAIN_HASH_MISMATCH",
                "entries[%d].seq is %d，链序断裂" % (index, entry.seq),
            )
        if entry.prev_sha256 != expected_prev:
            raise HardRuleError(
                "REGISTRY_CHAIN_HASH_MISMATCH",
                "entries[%d].prev_sha256 与前一条不衔接" % index,
            )
        if entry.adapter_id in seen:
            raise HardRuleError(
                "REGISTRY_ADAPTER_DUPLICATE",
                "adapter_id %r 重复登记" % entry.adapter_id,
            )
        seen.add(entry.adapter_id)
        digest = _canonical_digest(
            entry.seq,
            entry.adapter_id,
            entry.source_type,
            entry.version,
            entry.required_fields,
            entry.prev_sha256,
        )
        if digest != entry.entry_sha256:
            raise HardRuleError(
                "REGISTRY_CHAIN_HASH_MISMATCH",
                "entries[%d] 摘要不符（登记后内容被改动）" % index,
            )
        expected_prev = entry.entry_sha256
    return True


# -- 首批适配器（覆盖矩阵 §3，代码修复载体） ---------------------------------
_DEFAULT_ADAPTER_SPECS: Tuple[AdapterSpec, ...] = (
    AdapterSpec(
        adapter_id="check_code",
        source_type="unittest_runner",
        version="v1",
        required_fields=(
            ("rc", "int"),
            ("tests_outside_workspace", "bool"),
            ("test_sha256_before", "str"),
            ("test_sha256_after", "str"),
        ),
    ),
    AdapterSpec(
        adapter_id="hidden_check",
        source_type="unittest_runner",
        version="v1",
        required_fields=(
            ("test_sha256_before", "str"),
            ("test_sha256_after", "str"),
            ("errors", "tuple"),
        ),
    ),
    AdapterSpec(
        adapter_id="gate_summary",
        source_type="sealed_receipt",
        version="v1",
        required_fields=(("base_rc", "int"), ("ref_rc", "int")),
    ),
    AdapterSpec(
        adapter_id="manifest_sha256",
        source_type="sealed_receipt",
        version="v1",
        required_fields=(
            ("file_sha256", "str"),
            ("expected_sha256", "str"),
            ("rerun_path", "str"),
            ("artifact_exists", "bool"),
        ),
    ),
    AdapterSpec(
        adapter_id="human_signoff",
        source_type="human_signoff",
        version="v1",
        required_fields=(
            ("signer", "str"),
            ("signed_at", "str"),
            ("artifact_sha256", "str"),
        ),
    ),
)


def _reject_self_assertion(payload: Dict[str, Any]) -> None:
    for key in payload:
        if type(key) is not str:
            raise HardRuleError(
                "REGISTRY_ADAPTER_PAYLOAD_INVALID", "payload keys must be str"
            )
        if key.lower() in _SELF_ASSERTION_KEYS:
            raise HardRuleError(
                "REGISTRY_ADAPTER_SELF_ASSERTED",
                "payload key %r 属自证权威，不构成注册表权威" % key,
            )
    for name in ("statement", "note", "claim_text", "reason"):
        value = payload.get(name)
        if type(value) is str:
            lowered = value.lower()
            for phrase in _AUTHORITY_PHRASES:
                if phrase in lowered:
                    raise HardRuleError(
                        "REGISTRY_ADAPTER_SELF_ASSERTED",
                        "文本自证权威 %r 不构成权威来源" % value,
                    )


def _check_check_code(payload: Dict[str, Any]) -> None:
    if payload["rc"] != 0:
        raise HardRuleError(
            "REGISTRY_ADAPTER_RC_NONZERO", "check_code.py 退出码必须为 0"
        )
    if payload["tests_outside_workspace"] is not True:
        raise HardRuleError(
            "REGISTRY_ADAPTER_ISOLATION_REQUIRED", "测试必须运行在工作区之外"
        )
    _require_sha256("test_sha256_before", payload["test_sha256_before"])
    _require_sha256("test_sha256_after", payload["test_sha256_after"])
    if payload["test_sha256_before"] != payload["test_sha256_after"]:
        raise HardRuleError(
            "REGISTRY_ADAPTER_HASH_MISMATCH", "测试文件 sha 前后不一致"
        )


def _check_hidden_check(payload: Dict[str, Any]) -> None:
    _require_sha256("test_sha256_before", payload["test_sha256_before"])
    _require_sha256("test_sha256_after", payload["test_sha256_after"])
    if payload["test_sha256_before"] != payload["test_sha256_after"]:
        raise HardRuleError(
            "REGISTRY_ADAPTER_HASH_MISMATCH", "hidden_check 测试 sha 前后不一致"
        )
    errors = payload["errors"]
    for item in errors:
        check_type("errors[]", item, "str")
    if errors:
        raise HardRuleError(
            "REGISTRY_ADAPTER_ERRORS_PRESENT", "hidden_check.errors 必须为空"
        )


def _check_gate_summary(payload: Dict[str, Any]) -> None:
    if payload["base_rc"] == 0 or payload["ref_rc"] != 0:
        raise HardRuleError(
            "REGISTRY_ADAPTER_ONE_WAY",
            "双向门不成立：需 base 未通过（rc!=0）且 ref 通过（rc=0）",
        )


def _check_manifest_sha256(payload: Dict[str, Any]) -> None:
    if payload["artifact_exists"] is not True:
        raise HardRuleError(
            "REGISTRY_ADAPTER_ARTIFACT_MISSING", "封板工件不存在"
        )
    _require_sha256("file_sha256", payload["file_sha256"])
    _require_sha256("expected_sha256", payload["expected_sha256"])
    if payload["file_sha256"] != payload["expected_sha256"]:
        raise HardRuleError(
            "REGISTRY_ADAPTER_HASH_MISMATCH", "封板工件 sha 与基线不符"
        )
    _require_text("rerun_path", payload["rerun_path"])


def _check_human_signoff(payload: Dict[str, Any]) -> None:
    for name in ("signer", "signed_at", "artifact_sha256"):
        value = payload[name]
        if not value or value != value.strip():
            raise HardRuleError(
                "REGISTRY_ADAPTER_SIGNOFF_MISSING", "人签字段 %s 不得为空" % name
            )
    _require_sha256("artifact_sha256", payload["artifact_sha256"])
    try:
        _datetime.fromisoformat(payload["signed_at"].replace("Z", "+00:00"))
    except ValueError:
        raise HardRuleError(
            "REGISTRY_ADAPTER_SIGNOFF_INVALID", "signed_at 不是 ISO-8601 日期"
        ) from None
    if "expected_sha256" in payload:
        check_type("expected_sha256", payload["expected_sha256"], "str")
        _require_sha256("expected_sha256", payload["expected_sha256"])
        if payload["expected_sha256"] != payload["artifact_sha256"]:
            raise HardRuleError(
                "REGISTRY_ADAPTER_HASH_MISMATCH", "人签工件 sha 与基线不符"
            )


_ADAPTER_VALIDATORS = {
    "check_code": _check_check_code,
    "hidden_check": _check_hidden_check,
    "gate_summary": _check_gate_summary,
    "manifest_sha256": _check_manifest_sha256,
    "human_signoff": _check_human_signoff,
}


class AuthorityAdapterRegistry:
    """权威适配器注册表：append-only 哈希链 + fail-closed 校验。"""

    def __init__(self, with_defaults: bool = True) -> None:
        check_type("AuthorityAdapterRegistry.with_defaults", with_defaults, "bool")
        self._specs: Dict[str, AdapterSpec] = {}
        self._chain: List[ChainEntry] = []
        if with_defaults:
            for spec in _DEFAULT_ADAPTER_SPECS:
                self.register(spec)

    def chain(self) -> Tuple[ChainEntry, ...]:
        entries = tuple(self._chain)
        verify_adapter_chain(entries)
        return entries

    def specs(self) -> Tuple[AdapterSpec, ...]:
        verify_adapter_chain(tuple(self._chain))
        return tuple(self._specs[entry.adapter_id] for entry in self._chain)

    def get(self, adapter_id: str) -> AdapterSpec:
        _require_text("adapter_id", adapter_id)
        spec = self._specs.get(adapter_id)
        if spec is None:
            raise HardRuleError(
                "REGISTRY_ADAPTER_UNREGISTERED", "适配器 %r 未注册" % adapter_id
            )
        return spec

    def covers(self, source_type: str) -> bool:
        check_type("source_type", source_type, "str")
        for spec in self._specs.values():
            if spec.source_type == source_type:
                return True
        return False

    def register(self, spec: AdapterSpec) -> AdapterSpec:
        if type(spec) is not AdapterSpec:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "adapter spec must be exactly AdapterSpec, got %s"
                % type(spec).__name__,
            )
        verify_adapter_chain(tuple(self._chain))
        if spec.adapter_id in self._specs:
            raise HardRuleError(
                "REGISTRY_ADAPTER_DUPLICATE", "适配器 %r 已注册" % spec.adapter_id
            )
        seq = len(self._chain)
        prev = self._chain[-1].entry_sha256 if self._chain else _GENESIS_SHA256
        digest = _canonical_digest(
            seq, spec.adapter_id, spec.source_type, spec.version,
            spec.required_fields, prev,
        )
        entry = ChainEntry(
            seq=seq,
            adapter_id=spec.adapter_id,
            source_type=spec.source_type,
            version=spec.version,
            required_fields=spec.required_fields,
            prev_sha256=prev,
            entry_sha256=digest,
        )
        self._chain.append(entry)
        self._specs[spec.adapter_id] = spec
        return spec

    def verify(self, adapter_id: str, payload: Dict[str, Any]) -> str:
        """校验一份证据载荷；通过返回其 ``source_type``，否则抛 ``HardRuleError``。"""
        spec = self.get(adapter_id)
        if type(payload) is not dict:
            raise HardRuleError(
                "REGISTRY_ADAPTER_PAYLOAD_INVALID",
                "payload must be exactly dict, got %s" % type(payload).__name__,
            )
        _reject_self_assertion(payload)

        declared_source = payload.get("source_type")
        if type(declared_source) is not str:
            raise HardRuleError(
                "REGISTRY_ADAPTER_SOURCE_MISMATCH", "payload 必须声明 source_type"
            )
        if declared_source not in ADAPTER_SOURCE_TYPES:
            raise HardRuleError(
                "REGISTRY_SOURCE_TYPE_INVALID",
                "source_type %r 不在三值封闭域（model_output 不存在）"
                % declared_source,
            )
        if declared_source != spec.source_type:
            raise HardRuleError(
                "REGISTRY_ADAPTER_SOURCE_MISMATCH",
                "适配器 %r 只接受 %r，收到 %r"
                % (adapter_id, spec.source_type, declared_source),
            )

        declared_version = payload.get("adapter_version")
        if type(declared_version) is not str or declared_version != spec.version:
            raise HardRuleError(
                "REGISTRY_ADAPTER_VERSION_MISMATCH",
                "adapter_version 必须为 %r" % spec.version,
            )

        for name, kind in spec.required_fields:
            if name not in payload:
                raise HardRuleError(
                    "REGISTRY_ADAPTER_FIELD_MISSING",
                    "适配器 %r 缺必需字段 %r" % (adapter_id, name),
                )
            check_type("payload.%s" % name, payload[name], kind)

        validator = _ADAPTER_VALIDATORS.get(adapter_id)
        if validator is None:
            raise HardRuleError(
                "REGISTRY_ADAPTER_VALIDATOR_MISSING",
                "适配器 %r 无 fail-closed 校验器" % adapter_id,
            )
        validator(payload)
        return spec.source_type


# ---------------------------------------------------------------------------
# 规则注册表
# ---------------------------------------------------------------------------
def _rule_sort_key(rule: HardRule) -> Tuple[Any, ...]:
    scope = rule.rule_key.scope
    return (
        rule.rule_key.domain,
        rule.rule_key.claim,
        scope.contract_id,
        scope.carrier_shape,
        scope.assertion_ids,
    )


class RuleRegistry:
    """精确键规则注册表；不做任何相似度匹配（匹配属 T2-4）。"""

    def __init__(
        self,
        assertion_index_path: Optional[str] = None,
        adapters: Optional[AuthorityAdapterRegistry] = None,
    ) -> None:
        if assertion_index_path is None:
            assertion_index_path = default_assertion_index_path()
        _require_text("assertion_index_path", assertion_index_path)
        self._index_path = assertion_index_path
        self._rows = load_assertion_index(assertion_index_path)
        self._methods = tuple(row.method for row in self._rows)
        self._method_set = frozenset(self._methods)
        self._contracts = frozenset(_CONTRACT_TO_FAMILY)
        families = frozenset(row.contract for row in self._rows)
        if families != frozenset(_CONTRACT_TO_FAMILY.values()):
            raise HardRuleError(
                "REGISTRY_INDEX_FAMILY_MISMATCH",
                "索引断言族 %s 与 R1 映射 %s 不一致"
                % (sorted(families), sorted(_CONTRACT_TO_FAMILY.values())),
            )
        self._questions = tuple(sorted({row.question for row in self._rows}))
        if adapters is None:
            self._adapters = AuthorityAdapterRegistry()
        elif type(adapters) is AuthorityAdapterRegistry:
            self._adapters = adapters
        else:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "adapters must be exactly AuthorityAdapterRegistry, got %s"
                % type(adapters).__name__,
            )
        self._rules: Dict[RuleKey, HardRule] = {}
        self._view = None

    def _publish(self, changes):
        # All successful updates replace the generation. Old tuples stay immutable.
        self._rules.update(changes)
        self._view = None

    # -- 只读元数据 ---------------------------------------------------------
    @property
    def adapters(self) -> AuthorityAdapterRegistry:
        return self._adapters

    @property
    def assertion_index_path(self) -> str:
        return self._index_path

    def assertion_rows(self) -> Tuple[Any, ...]:
        return tuple(self._rows)

    def assertion_methods(self) -> Tuple[str, ...]:
        """30 条断言方法，保持 TSV 逐行顺序（唯一来源）。"""
        return self._methods

    def assertion_triples(self) -> Tuple[Tuple[str, str, str], ...]:
        return tuple(
            (row.contract, row.assertion, row.question) for row in self._rows
        )

    def assertion_pairs(self) -> Tuple[Tuple[str, str], ...]:
        """``(contract, assertion)`` 模式只有 10 个；不得据此去重成 10 条断言。"""
        return tuple(sorted({(row.contract, row.assertion) for row in self._rows}))

    def questions(self) -> Tuple[str, ...]:
        return self._questions

    def methods_for(
        self, contract_id: str, questions: Optional[Tuple[str, ...]] = None
    ) -> Tuple[str, ...]:
        _require_text("contract_id", contract_id)
        if contract_id not in self._contracts:
            raise HardRuleError(
                "REGISTRY_CONTRACT_UNKNOWN", "契约 %r 不在断言索引中" % contract_id
            )
        selected = None
        if questions is not None:
            check_type("questions", questions, "tuple")
            if not questions:
                raise HardRuleError(
                    "REGISTRY_ASSERTION_EMPTY", "questions 不得为空元组"
                )
            allowed = set(self._questions)
            for question in questions:
                check_type("questions[]", question, "str")
                if question not in allowed:
                    raise HardRuleError(
                        "REGISTRY_QUESTION_UNKNOWN", "题号 %r 不存在" % question
                    )
            selected = set(questions)
        family = _CONTRACT_TO_FAMILY[contract_id]
        out = tuple(
            row.method
            for row in self._rows
            if row.contract == family
            and (selected is None or row.question in selected)
        )
        if not out:
            raise HardRuleError(
                "REGISTRY_ASSERTION_EMPTY",
                "%s 在 %s 下没有断言实例" % (contract_id, questions),
            )
        return out

    def scope_for(
        self,
        domain: str,
        contract_id: str,
        carrier_shape: Tuple[str, ...],
        questions: Optional[Tuple[str, ...]] = None,
    ) -> ScopeRef:
        return ScopeRef(
            domain=domain,
            contract_id=contract_id,
            carrier_shape=carrier_shape,
            assertion_ids=self.methods_for(contract_id, questions),
        )

    # -- 校验 ---------------------------------------------------------------
    def _validate_rule(self, rule: HardRule) -> None:
        if type(rule) is not HardRule:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "rule must be exactly HardRule, got %s" % type(rule).__name__,
            )
        key = rule.rule_key
        if key.scope.domain != key.domain:
            raise HardRuleError(
                "REGISTRY_SCOPE_DOMAIN_MISMATCH",
                "RuleKey.domain %r 与 ScopeRef.domain %r 不一致"
                % (key.domain, key.scope.domain),
            )
        for method in key.scope.assertion_ids:
            if method not in self._method_set:
                raise HardRuleError(
                    "REGISTRY_ASSERTION_NOT_IN_INDEX",
                    "%r 不在 ASSERTION_INDEX.tsv（不得自造断言编号）" % method,
                )
        for method in rule.evidence.assertion_ids:
            if method not in self._method_set:
                raise HardRuleError(
                    "REGISTRY_ASSERTION_NOT_IN_INDEX",
                    "%r 不在 ASSERTION_INDEX.tsv（不得自造断言编号）" % method,
                )
        scope_ids = set(key.scope.assertion_ids)
        evidence_ids = set(rule.evidence.assertion_ids)
        if not evidence_ids.issubset(scope_ids):
            raise HardRuleError(
                "REGISTRY_EVIDENCE_SCOPE_MISMATCH",
                "证据断言 %s 超出规则适用范围 %s"
                % (sorted(evidence_ids - scope_ids), sorted(scope_ids)),
            )
        if not self._adapters.covers(rule.evidence.source_type):
            raise HardRuleError(
                "REGISTRY_ADAPTER_UNREGISTERED",
                "source_type %r 无已注册适配器" % rule.evidence.source_type,
            )

    def _conflicts_with(self, key: RuleKey) -> Tuple[HardRule, ...]:
        out = []
        for other_key, other in self._rules.items():
            if other_key == key:
                continue
            if other_key.domain != key.domain:
                continue
            if other_key.scope != key.scope:
                continue
            if other_key.claim == key.claim:
                continue
            out.append(other)
        return tuple(sorted(out, key=_rule_sort_key))

    @staticmethod
    def _require_conflict_pair(new: HardRule, other: HardRule) -> None:
        if other.status is not RuleStatus.FROZEN:
            raise HardRuleError(
                "REGISTRY_CONFLICT_UNFROZEN",
                "同 scope 不同 claim 的既有规则必须已冻结：%r" % other.rule_key.claim,
            )
        if other.rule_key not in new.conflict_with:
            raise HardRuleError(
                "REGISTRY_CONFLICT_UNMARKED",
                "新规则未在 conflict_with 中登记既有规则 %r" % other.rule_key.claim,
            )
        if new.rule_key not in other.conflict_with:
            raise HardRuleError(
                "REGISTRY_CONFLICT_UNMARKED",
                "既有规则未反向登记新规则 %r（冲突必须双向声明）" % new.rule_key.claim,
            )

    # -- 注册 ---------------------------------------------------------------
    def register(self, rule: HardRule) -> HardRule:
        self._validate_rule(rule)
        key = rule.rule_key
        if key in self._rules:
            raise HardRuleError(
                "REGISTRY_DUPLICATE_KEY",
                "精确键已注册：%s / %s / %s"
                % (key.domain, key.claim, key.scope.contract_id),
            )
        for other in self._conflicts_with(key):
            self._require_conflict_pair(rule, other)
        self._publish({key: rule})
        return rule

    def register_many(self, rules: Tuple[HardRule, ...]) -> Tuple[HardRule, ...]:
        """原子批量注册：任一条被拒则整体不落盘。"""
        check_type("rules", rules, "tuple")
        if not rules:
            return ()
        for rule in rules:
            self._validate_rule(rule)
        seen = set()
        for rule in rules:
            key = rule.rule_key
            if key in seen or key in self._rules:
                raise HardRuleError(
                    "REGISTRY_DUPLICATE_KEY",
                    "批量注册含重复精确键：%r" % key.claim,
                )
            seen.add(key)
        groups = {}
        for other in self._rules.values():
            key = other.rule_key
            groups.setdefault((key.domain, key.scope), []).append(other)
        for rule in rules:
            key = rule.rule_key
            group = groups.setdefault((key.domain, key.scope), [])
            for other in group:
                self._require_conflict_pair(rule, other)
                if other.rule_key in seen:
                    self._require_conflict_pair(other, rule)
            group.append(rule)
        self._publish({rule.rule_key: rule for rule in rules})
        return tuple(rules)

    # -- 查询 ---------------------------------------------------------------
    def get(self, rule_key: RuleKey) -> HardRule:
        if type(rule_key) is not RuleKey:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "rule_key must be exactly RuleKey, got %s" % type(rule_key).__name__,
            )
        rule = self._rules.get(rule_key)
        if rule is None:
            raise HardRuleError(
                "REGISTRY_RULE_NOT_FOUND",
                "精确键未注册：%s / %s" % (rule_key.domain, rule_key.claim),
            )
        return rule

    def try_get(self, rule_key: RuleKey) -> Optional[HardRule]:
        if type(rule_key) is not RuleKey:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "rule_key must be exactly RuleKey, got %s" % type(rule_key).__name__,
            )
        return self._rules.get(rule_key)

    def __contains__(self, rule_key: object) -> bool:
        return type(rule_key) is RuleKey and rule_key in self._rules

    def __len__(self) -> int:
        return len(self._rules)

    def query(
        self,
        domain: Optional[str] = None,
        contract_id: Optional[str] = None,
        status: Optional[RuleStatus] = None,
    ) -> Tuple[HardRule, ...]:
        if domain is not None:
            _require_text("domain", domain)
        if contract_id is not None:
            _require_text("contract_id", contract_id)
        if status is not None and type(status) is not RuleStatus:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "status must be RuleStatus, got %s" % type(status).__name__,
            )
        selected = [
            rule
            for rule in self._rules.values()
            if (domain is None or rule.rule_key.domain == domain)
            and (contract_id is None or rule.rule_key.scope.contract_id == contract_id)
            and (status is None or rule.status is status)
        ]
        return tuple(sorted(selected, key=_rule_sort_key))

    def all_rules(self) -> Tuple[HardRule, ...]:
        return self.query()

    def snapshot(self) -> Tuple[HardRule, ...]:
        """只读快照：含 FROZEN/REVOKED，供审计与 T2-4 精确键匹配使用。"""
        if self._view is None:
            self._view = self.query()
        return self._view

    def candidates(self, domain: str, contract_id: str) -> Tuple[HardRule, ...]:
        """T2-4 预留只读接口：只返回 ACTIVE 候选，匹配由 match.py 做精确键比较。"""
        _require_text("domain", domain)
        _require_text("contract_id", contract_id)
        return self.query(domain=domain, contract_id=contract_id, status=RuleStatus.ACTIVE)

    # -- 状态迁移 -----------------------------------------------------------
    def freeze(self, rule_key: RuleKey, against: RuleKey) -> HardRule:
        if type(rule_key) is not RuleKey:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "rule_key must be exactly RuleKey, got %s" % type(rule_key).__name__,
            )
        if type(against) is not RuleKey:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "against must be exactly RuleKey, got %s" % type(against).__name__,
            )
        if against == rule_key:
            raise HardRuleError(
                "SCHEMA_CONFLICT_SELF", "rule cannot conflict with itself"
            )
        target = self.get(rule_key)
        if target.status is RuleStatus.REVOKED:
            raise HardRuleError(
                "SCHEMA_TERMINAL_STATE", "REVOKED is terminal; cannot be frozen"
            )
        if against in target.conflict_with:
            conflicts = target.conflict_with
        else:
            conflicts = target.conflict_with + (against,)
        updated = replace(
            target, status=RuleStatus.FROZEN, conflict_with=conflicts
        )
        self._publish({rule_key: updated})
        return updated

    def transition(self, rule_key: RuleKey, new_status: RuleStatus) -> HardRule:
        if type(rule_key) is not RuleKey:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "rule_key must be exactly RuleKey, got %s" % type(rule_key).__name__,
            )
        if type(new_status) is not RuleStatus:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "new_status must be RuleStatus, got %s" % type(new_status).__name__,
            )
        rule = self.get(rule_key)
        if new_status is RuleStatus.REVOKED:
            # REVOKED 为终态，且 schema 要求终态不得携带 conflict_with
            updated = replace(rule, status=RuleStatus.REVOKED, conflict_with=())
        else:
            updated = rule.transition_to(new_status)
        self._publish({rule_key: updated})
        return updated

    def revoke(self, rule_key: RuleKey) -> HardRule:
        return self.transition(rule_key, RuleStatus.REVOKED)
