"""M4a T2-4 硬规则精确键匹配（锁死基准 v1.0）。

实现依据（唯一）：

  - ``A2A-VEC/M4a_任务卡_20261204.md`` §4 B1（sha256 ``8701af3f…``）
  - ``A2A-VEC/M4a_覆盖矩阵_20261204.md`` 行 13 / N-B1-01 / N-B1-02
    （sha256 ``30091ab7…``）

匹配纪律（B1）：

1. 只做**精确键相等**：``RuleKey(domain, claim, scope)`` 严格相等，外加
   ``scope_schema`` 双向强校验（键集合相等、逐项类型与值严格相等）。
   版本号、``check_code.py`` sha 等钉死值都放在 ``scope_schema`` 内，按同一口径比对。
2. 不做任何相似度、近似、模糊或"召回后再精确复核"的折中路径；本模块不引入
   任何哈希相似度依赖，也不调用任何距离函数。
3. 规则集只经 ``registry.RuleRegistry.snapshot()`` 公开快照接口获取；
   不读 ``store.py`` / ``ledger.py``，不碰 registry 的私有状态。
4. 失败统一抛 ``HardRuleError(code)``，不返回半有效对象。

精确键四态：

===== ========================================== =========================
状态   判定                                       错误码
===== ========================================== =========================
命中   键全等 ∧ 状态 ACTIVE ∧ scope 覆盖           返回该 ``HardRule``
键缺失 任一键分量不等 / 快照无此规则                ``MATCH_KEY_NOT_FOUND``
越界   ``scope_schema`` 键集或值不严格相等          ``SCHEMA_SCOPE_MISMATCH``
非活跃 状态 FROZEN                                 ``MATCH_RULE_FROZEN``
       状态 REVOKED（终态，不可复活）              ``MATCH_RULE_REVOKED``
===== ========================================== =========================
"""

from __future__ import annotations

from types import MappingProxyType
from datetime import datetime
from .schema import _parse_timestamp, _compare_timestamps
from typing import Any, Dict, Mapping, Tuple

from .registry import RuleRegistry
from .schema import (
    HardRule,
    HardRuleError,
    RuleKey,
    RuleStatus,
    ScopeRef,
    TASK_OUTPUT_KEYS,
    check_type,
)

__all__ = ["RuleMatcher", "match_snapshot"]


# ---------------------------------------------------------------------------
# 请求侧 scope_schema 强校验（范围 ≠ 任务输出）
# ---------------------------------------------------------------------------
def _validate_request_scope(scope_schema: Mapping[str, Any]) -> Dict[str, Any]:
    """校验匹配请求的适用范围；返回普通 dict 快照。

    口径与 ``schema.HardRule.scope_schema`` 一致：只允许标量或标量元组，
    出现任务实例输出键、嵌套映射或非标量一律拒绝。
    """
    if type(scope_schema) is not dict and type(scope_schema) is not MappingProxyType:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "scope_schema must be exactly dict/MappingProxyType, got %s"
            % type(scope_schema).__name__,
        )
    if not scope_schema:
        raise HardRuleError("SCHEMA_VALUE_INVALID", "scope_schema must not be empty")

    normalized: Dict[str, Any] = {}
    for key, value in scope_schema.items():
        if type(key) is not str or not key or key != key.strip():
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID",
                "scope_schema key must be a non-empty trimmed str",
            )
        if key in TASK_OUTPUT_KEYS or "claim.json" in key:
            raise HardRuleError(
                "SCHEMA_SCOPE_OUTPUT_LEAK",
                "scope_schema key %r is task output, not applicability" % key,
            )
        if type(value) is dict:
            raise HardRuleError(
                "SCHEMA_SCOPE_OUTPUT_LEAK",
                "scope_schema[%r] nests a mapping; applicability values must be scalar"
                % key,
            )
        if value is not None and type(value) not in (str, int, bool, tuple):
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
    return normalized


def _strict_equal(left: Any, right: Any) -> bool:
    """类型与值双重严格相等：``True`` 不等同于 ``1``，元组逐项递归。"""
    if type(left) is not type(right):
        return False
    if type(left) is tuple:
        if len(left) != len(right):
            return False
        for left_item, right_item in zip(left, right):
            if not _strict_equal(left_item, right_item):
                return False
        return True
    return left == right


def _require_scope_coverage(rule: HardRule, request_scope: Mapping[str, Any]) -> None:
    declared = rule.scope_schema
    declared_keys = set(declared.keys())
    request_keys = set(request_scope.keys())
    if declared_keys != request_keys:
        raise HardRuleError(
            "SCHEMA_SCOPE_MISMATCH",
            "scope_schema 键集合不覆盖：缺 %s，多 %s"
            % (sorted(declared_keys - request_keys), sorted(request_keys - declared_keys)),
        )
    for key in sorted(declared_keys):
        if not _strict_equal(declared[key], request_scope[key]):
            raise HardRuleError(
                "SCHEMA_SCOPE_MISMATCH",
                "scope_schema[%r] 不相等：规则=%r 请求=%r"
                % (key, declared[key], request_scope[key]),
            )


# ---------------------------------------------------------------------------
# 快照索引与精确匹配
# ---------------------------------------------------------------------------
def _build_index(snapshot: Tuple[HardRule, ...]) -> Dict[RuleKey, HardRule]:
    check_type("snapshot", snapshot, "tuple")
    index: Dict[RuleKey, HardRule] = {}
    for position, rule in enumerate(snapshot):
        if type(rule) is not HardRule:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "snapshot[%d] must be exactly HardRule, got %s"
                % (position, type(rule).__name__),
            )
        if type(rule.rule_key) is not RuleKey:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "snapshot[%d].rule_key must be exactly RuleKey, got %s"
                % (position, type(rule.rule_key).__name__),
            )
        if rule.rule_key in index:
            raise HardRuleError(
                "MATCH_SNAPSHOT_DUPLICATE",
                "snapshot 含重复精确键：%s / %s"
                % (rule.rule_key.domain, rule.rule_key.claim),
            )
        index[rule.rule_key] = rule
    return index


def _match_index(
    index: Mapping[RuleKey, HardRule],
    rule_key: RuleKey,
    scope_schema: Mapping[str, Any],
    *, as_of=None,
) -> HardRule:
    if type(rule_key) is not RuleKey:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "rule_key must be exactly RuleKey, got %s" % type(rule_key).__name__,
        )
    if type(rule_key.scope) is not ScopeRef:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "rule_key.scope must be exactly ScopeRef, got %s"
            % type(rule_key.scope).__name__,
        )
    request_scope = _validate_request_scope(scope_schema)

    rule = index.get(rule_key)
    if rule is None:
        raise HardRuleError(
            "MATCH_KEY_NOT_FOUND",
            "无精确键命中：%s / %s / %s"
            % (rule_key.domain, rule_key.claim, rule_key.scope.contract_id),
        )

    if rule.status is not RuleStatus.ACTIVE:
        if rule.status is RuleStatus.FROZEN:
            raise HardRuleError(
                "MATCH_RULE_FROZEN",
                "规则已冻结，不得用于匹配：%r" % rule.rule_key.claim,
            )
        if rule.status is RuleStatus.REVOKED:
            raise HardRuleError(
                "MATCH_RULE_REVOKED",
                "规则已撤销（终态），不得复活或匹配：%r" % rule.rule_key.claim,
            )
        raise HardRuleError(
            "MATCH_RULE_NOT_ACTIVE",
            "规则状态不是 ACTIVE：%r" % (rule.status,),
        )

    _require_scope_coverage(rule, request_scope)
    start = _parse_timestamp("valid_from", rule.valid_from)
    now = datetime.now(start.tzinfo) if as_of is None else _parse_timestamp("as_of", as_of)
    end = _parse_timestamp("valid_until", rule.valid_until) if rule.valid_until else None
    if (_compare_timestamps("as_of", now, "valid_from", start) < 0 or
            (end is not None and _compare_timestamps("as_of", now, "valid_until", end) > 0)):
        raise HardRuleError("MATCH_RULE_NOT_ACTIVE", "outside rule validity interval")

    if rule.rule_key != rule_key:
        raise HardRuleError(
            "MATCH_KEY_NOT_FOUND", "精确键在索引中发生漂移，拒绝返回"
        )
    return rule


def match_snapshot(
    snapshot: Tuple[HardRule, ...],
    rule_key: RuleKey,
    scope_schema: Mapping[str, Any],
    *, as_of=None,
) -> HardRule:
    """在只读快照上做一次精确匹配；命中返回原 ``HardRule`` 对象。"""
    return _match_index(_build_index(snapshot), rule_key, scope_schema, as_of=as_of)


class RuleMatcher:
    """绑定 ``RuleRegistry`` 的精确匹配器；每次匹配只读 ``snapshot()``。"""

    def __init__(self, registry: RuleRegistry) -> None:
        if type(registry) is not RuleRegistry:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "registry must be exactly RuleRegistry, got %s"
                % type(registry).__name__,
            )
        self._registry = registry
        self._cache = (None, None)

    @property
    def registry(self) -> RuleRegistry:
        return self._registry

    def match(
        self, rule_key: RuleKey, scope_schema: Mapping[str, Any], *, as_of=None
    ) -> HardRule:
        snapshot = self._registry.snapshot()
        previous, index = self._cache
        if snapshot is not previous:
            index = _build_index(snapshot)
            self._cache = (snapshot, index)
        return _match_index(index, rule_key, scope_schema, as_of=as_of)
