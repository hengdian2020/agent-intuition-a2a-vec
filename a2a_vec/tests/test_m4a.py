"""M4a T2-2 测试：schema 五条硬约束正负例 + 断言编号来源纪律。

锁死基准：``M4a_任务卡_20261204.md`` §3 / ``M4a_覆盖矩阵_20261204.md`` §4.2–§4.3。
断言编号一律取自 ``ASSERTION_INDEX.tsv``（30 行），不在测试内硬编码清单。
"""

import ast
import json
import multiprocessing
import os
import re
import sys
import tempfile
import time
import unittest
from unittest import mock
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from types import MappingProxyType

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from a2a_vec.hard_rule import (
    ASSERTION_METHOD_RE,
    Evidence,
    HardRule,
    HardRuleError,
    RuleKey,
    RuleStatus,
    ScopeRef,
    check_type,
    load_assertion_index,
)

from a2a_vec.hard_rule.registry import (
    ADAPTER_SOURCE_TYPES,
    ASSERTION_INDEX_RELATIVE,
    AdapterSpec,
    AuthorityAdapterRegistry,
    ChainEntry,
    RuleRegistry,
    default_assertion_index_path,
    verify_adapter_chain,
)

from a2a_vec.hard_rule.match import (
    RuleMatcher,
    match_snapshot,
)

from a2a_vec.hard_rule.anchor_checks import (
    AnchorCheckResult,
    DEFAULT_ASSERTION_INDEX_PATH,
    DEFAULT_GATE_SUMMARY_PATH,
    DEFAULT_HIDDEN_ROOT,
    VersionPins,
    check_anchor,
    check_applicability,
    check_dependency_overflow,
    check_granularity,
    check_version_drift,
    collect_hidden_methods,
    file_sha256,
    load_assertion_catalog,
    read_gate_summary,
    read_version_facts,
)

from a2a_vec.hard_rule import store_lock as store_lock_module
from a2a_vec.hard_rule.store_lock import (
    GENESIS_SHA256,
    LockedChainStore,
    WriterLock,
    canonical_json,
)

INDEX_PATH = PROJECT_ROOT / "RE_SKELETON_20261204" / "R3" / "evidence" / "ASSERTION_INDEX.tsv"
SCHEMA_SOURCE = PROJECT_ROOT / "a2a_vec" / "hard_rule" / "schema.py"

VALID_FROM = "2026-12-10T14:00:00+08:00"
VALID_UNTIL = "2027-12-10T14:00:00+08:00"


# ---------------------------------------------------------------------------
# 取数助手：断言编号唯一来源 = ASSERTION_INDEX.tsv
# ---------------------------------------------------------------------------
def index_rows():
    return load_assertion_index(str(INDEX_PATH))


def methods(family, questions=None):
    out = []
    for row in index_rows():
        if row.contract != family:
            continue
        if questions is not None and row.question not in questions:
            continue
        out.append(row.method)
    return tuple(out)


def make_scope(contract="RC-01", family="A1", questions=("Q01",), carrier=("svc_retry.slot",)):
    return ScopeRef(
        domain="m4a.code_fix",
        contract_id=contract,
        carrier_shape=tuple(carrier),
        assertion_ids=methods(family, questions),
    )


def make_evidence(ids=None, **overrides):
    kwargs = dict(
        source_type="unittest_runner",
        source_sha256="a" * 64,
        artifact_path="A2A-VEC/M4a_evidence/SCHEMA_SELFTEST.stdout",
        assertion_ids=methods("A1", ("Q01",)) if ids is None else ids,
        observed_at=VALID_FROM,
        recorded_at=VALID_FROM,
    )
    kwargs.update(overrides)
    return Evidence(**kwargs)


def make_rule_key(scope_obj=None, claim="retry ceiling must be monotone"):
    return RuleKey(
        domain="m4a.code_fix",
        claim=claim,
        scope=make_scope() if scope_obj is None else scope_obj,
    )


def make_rule(**overrides):
    kwargs = dict(
        rule_key=make_rule_key(),
        scope_schema={"window": "daily", "retry_ceiling_max": 3},
        evidence=make_evidence(),
        valid_from=VALID_FROM,
        valid_until=VALID_UNTIL,
        observed_at=None,
        recorded_at=None,
        status=RuleStatus.ACTIVE,
        conflict_with=(),
        n_success=0,
        n_fail=0,
    )
    kwargs.update(overrides)
    return HardRule(**kwargs)


class _ClaimOutput(object):
    """任务实例输出样例：不得冒充 scope / scope_schema。"""

    line_count = 42
    diff = -1


class HardRuleTestCase(unittest.TestCase):
    def expect_code(self, code, fn, *args, **kwargs):
        with self.assertRaises(HardRuleError) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(code, ctx.exception.code, "unexpected reject code")
        return ctx.exception


# ---------------------------------------------------------------------------
# 约束 1：精确类型 type(v) is TYPES[kind]，bool/int 双向拒
# ---------------------------------------------------------------------------
class TestStrictTypes(HardRuleTestCase):
    def test_positive_exact_types_accepted(self):
        self.assertEqual(9, len(make_scope(questions=("Q01", "Q03", "Q07")).assertion_ids))
        rule = make_rule(n_success=3, n_fail=1)
        self.assertIs(3, rule.n_success)
        self.assertIs(1, rule.n_fail)

    def test_bool_rejected_as_int(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, n_success=True)
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, n_fail=False)

    def test_int_rejected_as_bool(self):
        # 1 不能冒充 bool，True 才是 bool
        self.expect_code("SCHEMA_TYPE_MISMATCH", check_type, "flag", 1, "bool")
        self.expect_code("SCHEMA_TYPE_MISMATCH", check_type, "flag", 0, "bool")
        self.assertIsNone(check_type("flag", True, "bool"))

    def test_int_field_rejects_str_and_float(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, n_success="3")
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, n_fail=1.0)

    def test_subclass_rejected_proving_no_isinstance(self):
        class SneakyStr(str):
            pass

        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            ScopeRef,
            domain=SneakyStr("m4a.code_fix"),
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=methods("A1", ("Q01",)),
        )

    def test_carrier_shape_requires_exact_tuple(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            ScopeRef,
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=["svc_retry.slot"],
            assertion_ids=methods("A1", ("Q01",)),
        )

    def test_status_requires_enum_member(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, status="ACTIVE")
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, status=None)

    def test_schema_source_has_no_isinstance(self):
        source = SCHEMA_SOURCE.read_text(encoding="utf-8")
        self.assertNotIn("isinstance(", source, "T2-2 不得用 isinstance 做类型校验")
        self.assertIn("expected = TYPES[kind]", source)
        self.assertIn("type(value) is not expected", source)

    def test_negative_count_rejected(self):
        self.expect_code("SCHEMA_VALUE_INVALID", make_rule, n_success=-1)


# ---------------------------------------------------------------------------
# 约束 2：scope_schema 是适用范围，ScopeRef 与任务输出类型不可混
# ---------------------------------------------------------------------------
class TestScopeIsNotOutput(HardRuleTestCase):
    def test_positive_scope_from_index(self):
        scope = make_scope(contract="RC-02", family="A2", questions=("Q02", "Q05", "Q08"))
        self.assertEqual(12, len(scope.assertion_ids))
        self.assertEqual("RC-02", scope.contract_id)

    def test_positive_scope_schema_applicability(self):
        rule = make_rule(scope_schema={"window": "daily", "max_retry": 3, "strict": True})
        self.assertEqual("daily", rule.scope_schema["window"])

    def test_scope_rejects_dict(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            RuleKey,
            domain="m4a.code_fix",
            claim="claim",
            scope={"domain": "m4a.code_fix", "line_count": 42},
        )

    def test_rulekey_rejects_task_output_object(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            RuleKey,
            domain="m4a.code_fix",
            claim="claim",
            scope=_ClaimOutput(),
        )

    def test_scope_ref_rejects_output_as_domain(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            ScopeRef,
            domain=_ClaimOutput(),
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=methods("A1", ("Q01",)),
        )

    def test_scope_schema_rejects_task_output_key(self):
        self.expect_code(
            "SCHEMA_SCOPE_OUTPUT_LEAK", make_rule, scope_schema={"line_count": 42}
        )
        self.expect_code(
            "SCHEMA_SCOPE_OUTPUT_LEAK", make_rule, scope_schema={"output": "doc.json"}
        )
        self.expect_code(
            "SCHEMA_SCOPE_OUTPUT_LEAK", make_rule, scope_schema={"claim.json": "rows"}
        )

    def test_scope_schema_rejects_nested_mapping(self):
        self.expect_code(
            "SCHEMA_SCOPE_OUTPUT_LEAK", make_rule, scope_schema={"window": {"rows": 1}}
        )

    def test_scope_schema_is_read_only_after_construction(self):
        rule = make_rule()
        with self.assertRaises(TypeError):
            rule.scope_schema["line_count"] = 42  # type: ignore[index]
        self.assertNotIn("line_count", rule.scope_schema)

    def test_scope_schema_requires_dict(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, scope_schema=[("window", "daily")])
        self.expect_code("SCHEMA_VALUE_INVALID", make_rule, scope_schema={})

    def test_assertion_family_must_match_contract(self):
        self.expect_code(
            "SCHEMA_ASSERTION_CONTRACT_MISMATCH",
            ScopeRef,
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=methods("A2", ("Q02",)),
        )

    def test_scope_ref_is_frozen_and_hashable(self):
        scope = make_scope()
        with self.assertRaises(FrozenInstanceError):
            scope.contract_id = "RC-02"  # type: ignore[misc]
        self.assertEqual(scope, make_scope())
        self.assertEqual(1, len({scope, make_scope()}))


# ---------------------------------------------------------------------------
# 约束 3：observed_at/recorded_at 缺省退化为 valid_from，不改有效期
# ---------------------------------------------------------------------------
class TestTimeDegradation(HardRuleTestCase):
    def test_defaults_degrade_to_valid_from(self):
        rule = make_rule(observed_at=None, recorded_at=None)
        self.assertEqual(VALID_FROM, rule.observed_at)
        self.assertEqual(VALID_FROM, rule.recorded_at)
        self.assertEqual(VALID_FROM, rule.valid_from)
        self.assertEqual(VALID_UNTIL, rule.valid_until)

    def test_explicit_times_preserved(self):
        observed = "2026-12-10T15:00:00+08:00"
        recorded = "2026-12-10T16:00:00+08:00"
        rule = make_rule(observed_at=observed, recorded_at=recorded)
        self.assertEqual(observed, rule.observed_at)
        self.assertEqual(recorded, rule.recorded_at)
        self.assertEqual(VALID_FROM, rule.valid_from)

    def test_recorded_defaults_to_observed(self):
        observed = "2026-12-10T15:00:00+08:00"
        rule = make_rule(observed_at=observed, recorded_at=None)
        self.assertEqual(observed, rule.observed_at)
        self.assertEqual(observed, rule.recorded_at)

    def test_valid_until_before_valid_from_rejected(self):
        self.expect_code(
            "SCHEMA_TIME_ORDER", make_rule, valid_until="2026-12-09T14:00:00+08:00"
        )

    def test_invalid_timestamp_rejected(self):
        self.expect_code("SCHEMA_TIME_INVALID", make_rule, valid_from="2026/12/10 14:00")
        self.expect_code("SCHEMA_TIME_INVALID", make_rule, observed_at="yesterday")

    def test_timestamp_must_be_str(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, valid_from=20261210)

    def test_recorded_before_observed_rejected(self):
        self.expect_code(
            "SCHEMA_TIME_ORDER",
            make_rule,
            observed_at="2026-12-10T16:00:00+08:00",
            recorded_at="2026-12-10T15:00:00+08:00",
        )

    def test_naive_and_aware_mix_rejected(self):
        self.expect_code(
            "SCHEMA_TIME_ORDER",
            make_rule,
            observed_at="2026-12-10T15:00:00",
            recorded_at="2026-12-10T16:00:00+08:00",
        )


# ---------------------------------------------------------------------------
# 约束 4：conflict_with 非空 ⇒ FROZEN；REVOKED 终态
# ---------------------------------------------------------------------------
class TestConflictAndTerminal(HardRuleTestCase):
    def other_key(self):
        return make_rule_key(claim="another claim on the same scope")

    def test_positive_conflict_requires_frozen(self):
        rule = make_rule(status=RuleStatus.FROZEN, conflict_with=(self.other_key(),))
        self.assertIs(RuleStatus.FROZEN, rule.status)
        self.assertEqual(1, len(rule.conflict_with))

    def test_conflict_with_active_rejected(self):
        self.expect_code(
            "SCHEMA_CONFLICT_STATE",
            make_rule,
            status=RuleStatus.ACTIVE,
            conflict_with=(self.other_key(),),
        )

    def test_conflict_with_revoked_rejected(self):
        self.expect_code(
            "SCHEMA_CONFLICT_STATE",
            make_rule,
            status=RuleStatus.REVOKED,
            conflict_with=(self.other_key(),),
        )

    def test_conflict_with_self_rejected(self):
        self.expect_code(
            "SCHEMA_CONFLICT_SELF",
            make_rule,
            status=RuleStatus.FROZEN,
            conflict_with=(make_rule_key(),),
        )

    def test_conflict_with_duplicate_rejected(self):
        self.expect_code(
            "SCHEMA_CONFLICT_DUPLICATE",
            make_rule,
            status=RuleStatus.FROZEN,
            conflict_with=(self.other_key(), self.other_key()),
        )

    def test_conflict_with_requires_tuple_of_rulekey(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, conflict_with=[self.other_key()])
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_rule, conflict_with=("RC-01",))

    def test_revoked_is_terminal(self):
        revoked = make_rule(status=RuleStatus.REVOKED)
        self.assertEqual("SCHEMA_TERMINAL_STATE",
                         self.expect_code(
                             "SCHEMA_TERMINAL_STATE", revoked.transition_to, RuleStatus.ACTIVE
                         ).code)
        self.assertIs(RuleStatus.REVOKED,
                      revoked.transition_to(RuleStatus.REVOKED).status)

    def test_transitions(self):
        rule = make_rule()
        frozen = rule.transition_to(RuleStatus.FROZEN)
        self.assertIs(RuleStatus.FROZEN, frozen.status)
        self.assertIs(RuleStatus.ACTIVE, rule.status)
        revoked = frozen.transition_to(RuleStatus.REVOKED)
        self.assertIs(RuleStatus.REVOKED, revoked.status)
        self.assertNotEqual(rule, revoked)

    def test_transition_rejects_non_enum(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH",
                         make_rule().transition_to, "REVOKED")


# ---------------------------------------------------------------------------
# 约束 5：失败统一 HardRuleError(code)，不返回半有效对象
# ---------------------------------------------------------------------------
class TestFailClosed(HardRuleTestCase):
    def test_all_bad_inputs_raise_hardruleerror_only(self):
        bad_calls = [
            lambda: ScopeRef(domain=1, contract_id="RC-01",
                             carrier_shape=("a",), assertion_ids=("test_A1_D1_Q01",)),
            lambda: ScopeRef(domain="m4a.code_fix", contract_id="RC-99",
                             carrier_shape=("a",), assertion_ids=("test_A1_D1_Q01",)),
            lambda: RuleKey(domain="m4a.code_fix", claim="", scope=make_scope()),
            lambda: Evidence(source_type="model_output", source_sha256="a" * 64,
                             artifact_path="x", assertion_ids=("test_A1_D1_Q01",),
                             observed_at=VALID_FROM, recorded_at=VALID_FROM),
            lambda: Evidence(source_type="unittest_runner", source_sha256="NOT-A-SHA",
                             artifact_path="x", assertion_ids=("test_A1_D1_Q01",),
                             observed_at=VALID_FROM, recorded_at=VALID_FROM),
            lambda: make_rule(evidence={"source_type": "unittest_runner"}),
            lambda: make_rule(rule_key={"domain": "m4a.code_fix"}),
        ]
        for call in bad_calls:
            with self.assertRaises(HardRuleError):
                call()

    def test_error_carries_code_and_message(self):
        err = self.expect_code("SCHEMA_TYPE_MISMATCH", check_type, "f", True, "int")
        self.assertEqual("SCHEMA_TYPE_MISMATCH", err.code)
        self.assertIn("SCHEMA_TYPE_MISMATCH", str(err))
        self.assertIn("f", str(err))

    def test_error_code_must_be_non_empty_str(self):
        with self.assertRaises(TypeError):
            HardRuleError(123)
        with self.assertRaises(TypeError):
            HardRuleError("")

    def test_no_object_on_failed_construction(self):
        # 构造失败不产生可引用对象：引用只能在成功分支获得
        holder = []
        with self.assertRaises(HardRuleError):
            holder.append(make_rule(n_success=True))
        self.assertEqual([], holder)

    def test_evidence_source_type_closed(self):
        self.expect_code("SCHEMA_SOURCE_TYPE_INVALID", make_evidence,
                         source_type="model_output")
        self.expect_code("SCHEMA_SOURCE_TYPE_INVALID", make_evidence,
                         source_type="self_claim")
        for allowed in ("unittest_runner", "sealed_receipt", "human_signoff"):
            self.assertIsNotNone(make_evidence(source_type=allowed))


# ---------------------------------------------------------------------------
# 断言编号来源纪律：30 行、三元组唯一、A1/D1 三次非重复、二元组不得去重
# ---------------------------------------------------------------------------
class TestAssertionIndexDiscipline(HardRuleTestCase):
    def test_index_row_counts(self):
        rows = index_rows()
        self.assertEqual(30, len(rows))
        counts = {}
        for row in rows:
            counts[row.contract] = counts.get(row.contract, 0) + 1
        self.assertEqual({"A1": 9, "A2": 12, "A3": 9}, counts)

    def test_triple_unique_but_pair_collapses_to_ten(self):
        rows = index_rows()
        triples = {(row.contract, row.assertion, row.question) for row in rows}
        pairs = {(row.contract, row.assertion) for row in rows}
        self.assertEqual(30, len(triples))
        self.assertEqual(10, len(pairs))

    def test_a1_d1_reused_three_times_is_not_duplicate(self):
        hits = [row for row in index_rows()
                if row.contract == "A1" and row.assertion == "D1"]
        self.assertEqual(3, len(hits))
        self.assertEqual({"Q01", "Q03", "Q07"}, {row.question for row in hits})

    def test_q07_carries_two_contracts_not_a4(self):
        q07 = [row for row in index_rows() if row.question == "Q07"]
        self.assertEqual(6, len(q07))
        self.assertEqual({"A1", "A3"}, {row.contract for row in q07})
        self.assertFalse(any(row.contract == "A4" for row in index_rows()))

    def test_scope_keeps_all_nine_a1_methods(self):
        scope = make_scope(questions=("Q01", "Q03", "Q07"))
        self.assertEqual(9, len(scope.assertion_ids))
        self.assertEqual(3, len({m.split("_Q")[0] for m in scope.assertion_ids}))

    def test_duplicate_assertion_id_in_scope_rejected(self):
        ids = methods("A1", ("Q01",))
        self.expect_code(
            "SCHEMA_ASSERTION_ID_DUPLICATE",
            ScopeRef,
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=ids + (ids[0],),
        )

    def test_non_index_method_rejected(self):
        self.expect_code(
            "SCHEMA_ASSERTION_ID_INVALID",
            ScopeRef,
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=("test_A4_D1_Q01",),
        )
        self.expect_code(
            "SCHEMA_ASSERTION_ID_INVALID",
            ScopeRef,
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=(),
        )

    def test_evidence_assertion_ids_same_discipline(self):
        self.expect_code("SCHEMA_ASSERTION_ID_DUPLICATE", make_evidence,
                         ids=(("test_A1_D1_Q01",) * 2))
        self.expect_code("SCHEMA_ASSERTION_ID_INVALID", make_evidence,
                         ids=("Reflow_11",))

    def _write(self, text):
        handle, path = tempfile.mkstemp(suffix=".tsv")
        os.close(handle)
        self.addCleanup(os.unlink, path)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_loader_rejects_bad_header(self):
        path = self._write("question\tcontract\tassertion\n")
        self.expect_code("SCHEMA_INDEX_HEADER_INVALID", load_assertion_index, path)

    def test_loader_rejects_wrong_row_count(self):
        lines = INDEX_PATH.read_text(encoding="utf-8").splitlines()
        path = self._write("\n".join(lines[:-1]) + "\n")
        self.expect_code("SCHEMA_INDEX_ROW_COUNT", load_assertion_index, path)

    def test_loader_rejects_duplicate_triple(self):
        lines = INDEX_PATH.read_text(encoding="utf-8").splitlines()
        # 保持 30 行不变，把末行替换为首个数据行 ⇒ 三元组重复
        path = self._write("\n".join(lines[:-1] + [lines[1]]) + "\n")
        self.expect_code("SCHEMA_INDEX_TRIPLE_DUPLICATE", load_assertion_index, path)

    def test_loader_rejects_inconsistent_method(self):
        path = self._write(
            "question\tcontract\tassertion\tmethod\n"
            "Q02\tA1\tD1\ttest_A1_D1_Q01\n"
        )
        self.expect_code("SCHEMA_INDEX_ROW_INVALID", load_assertion_index, path)

    def test_loader_rejects_bad_row_width(self):
        path = self._write(
            "question\tcontract\tassertion\tmethod\n"
            "Q01\tA1\tD1\n"
        )
        self.expect_code("SCHEMA_INDEX_ROW_INVALID", load_assertion_index, path)

    def test_loader_rejects_empty_path(self):
        self.expect_code("SCHEMA_VALUE_INVALID", load_assertion_index, "")

    def test_method_regex_matches_all_index_rows(self):
        for row in index_rows():
            self.assertIsNotNone(ASSERTION_METHOD_RE.match(row.method))


# ---------------------------------------------------------------------------
# T2-3：registry.py —— 注册/查询/去重/状态迁移 + B2 权威适配器
# 锁死依据：M4a 任务卡 §2–§5；覆盖矩阵 §1(B2)/§3/§4.2
# ---------------------------------------------------------------------------

REGISTRY_SOURCE = PROJECT_ROOT / "a2a_vec" / "hard_rule" / "registry.py"


def make_registry(adapters=None):
    if adapters is None:
        return RuleRegistry(assertion_index_path=str(INDEX_PATH))
    return RuleRegistry(assertion_index_path=str(INDEX_PATH), adapters=adapters)


def sha(char="a"):
    return char * 64


def check_code_payload(**overrides):
    payload = {
        "adapter_version": "v1",
        "source_type": "unittest_runner",
        "rc": 0,
        "tests_outside_workspace": True,
        "test_sha256_before": sha("a"),
        "test_sha256_after": sha("a"),
    }
    payload.update(overrides)
    return payload


def hidden_payload(**overrides):
    payload = {
        "adapter_version": "v1",
        "source_type": "unittest_runner",
        "test_sha256_before": sha("b"),
        "test_sha256_after": sha("b"),
        "errors": (),
    }
    payload.update(overrides)
    return payload


def gate_payload(**overrides):
    payload = {
        "adapter_version": "v1",
        "source_type": "sealed_receipt",
        "base_rc": 1,
        "ref_rc": 0,
    }
    payload.update(overrides)
    return payload


def manifest_payload(**overrides):
    payload = {
        "adapter_version": "v1",
        "source_type": "sealed_receipt",
        "file_sha256": sha("d"),
        "expected_sha256": sha("d"),
        "rerun_path": "A2A-VEC/M4a_evidence/RUNTIME_311.log",
        "artifact_exists": True,
    }
    payload.update(overrides)
    return payload


def signoff_payload(**overrides):
    payload = {
        "adapter_version": "v1",
        "source_type": "human_signoff",
        "signer": "何工",
        "signed_at": "2026-12-10",
        "artifact_sha256": sha("e"),
    }
    payload.update(overrides)
    return payload


class TestRegistryIndexDiscipline(HardRuleTestCase):
    """assertion_ids 唯一来源 30 行索引：三元组唯一、二元组不得去重。"""

    def test_index_has_thirty_unique_methods(self):
        reg = make_registry()
        self.assertEqual(30, len(reg.assertion_methods()))
        self.assertEqual(30, len(set(reg.assertion_methods())))
        self.assertEqual(30, len(set(reg.assertion_triples())))

    def test_pairs_are_ten_but_methods_stay_thirty(self):
        reg = make_registry()
        self.assertEqual(10, len(reg.assertion_pairs()))
        self.assertEqual(30, len(reg.assertion_methods()))
        self.assertGreater(len(reg.assertion_methods()), len(reg.assertion_pairs()))

    def test_a1_d1_three_questions_preserved(self):
        reg = make_registry()
        hits = [m for m in reg.assertion_methods() if m.startswith("test_A1_D1_")]
        self.assertEqual(3, len(hits))
        self.assertEqual(
            {"test_A1_D1_Q01", "test_A1_D1_Q03", "test_A1_D1_Q07"}, set(hits)
        )

    def test_q07_keeps_six_assertions_across_two_contracts(self):
        reg = make_registry()
        a1 = reg.methods_for("RC-01", ("Q07",))
        a3 = reg.methods_for("RC-03", ("Q07",))
        self.assertEqual(3, len(a1))
        self.assertEqual(3, len(a3))
        self.assertEqual(6, len(set(a1) | set(a3)))

    def test_methods_for_contract_all_questions(self):
        reg = make_registry()
        self.assertEqual(9, len(reg.methods_for("RC-01")))
        self.assertEqual(12, len(reg.methods_for("RC-02")))
        self.assertEqual(9, len(reg.methods_for("RC-03")))

    def test_methods_for_unknown_contract_rejected(self):
        self.expect_code(
            "REGISTRY_CONTRACT_UNKNOWN", make_registry().methods_for, "RC-99"
        )

    def test_methods_for_unknown_question_rejected(self):
        self.expect_code(
            "REGISTRY_QUESTION_UNKNOWN",
            make_registry().methods_for,
            "RC-01",
            ("Q09",),
        )

    def test_methods_for_empty_selection_rejected(self):
        reg = make_registry()
        self.expect_code("REGISTRY_ASSERTION_EMPTY", reg.methods_for, "RC-01", ())
        self.expect_code(
            "REGISTRY_ASSERTION_EMPTY", reg.methods_for, "RC-01", ("Q02",)
        )

    def test_scope_for_builds_index_backed_scope(self):
        reg = make_registry()
        scope = reg.scope_for(
            "m4a.code_fix", "RC-01", ("svc_retry.slot",), ("Q01", "Q03", "Q07")
        )
        self.assertEqual(9, len(scope.assertion_ids))
        self.assertEqual(9, len(set(scope.assertion_ids)))
        self.assertEqual("RC-01", scope.contract_id)

    def test_default_index_path_points_to_locked_tsv(self):
        self.assertEqual(str(INDEX_PATH), default_assertion_index_path())
        self.assertTrue(default_assertion_index_path().endswith(ASSERTION_INDEX_RELATIVE))


class TestRegistryRegistration(HardRuleTestCase):
    """注册、精确键去重、原子批量、证据/断言一致性。"""

    def test_register_positive_and_get(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        self.assertIs(rule, reg.get(rule.rule_key))
        self.assertEqual(1, len(reg))
        self.assertIn(rule.rule_key, reg)
        self.assertIsNone(reg.try_get(make_rule_key(claim="absent")))

    def test_register_rejects_non_hardrule(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH", make_registry().register, {"rule_key": "x"}
        )

    def test_duplicate_exact_key_rejected(self):
        reg = make_registry()
        reg.register(make_rule())
        self.expect_code("REGISTRY_DUPLICATE_KEY", reg.register, make_rule())
        self.assertEqual(1, len(reg))

    def test_same_claim_different_scope_is_not_duplicate(self):
        reg = make_registry()
        first = make_rule()
        second = make_rule(
            rule_key=make_rule_key(scope_obj=make_scope(questions=("Q03",))),
            evidence=make_evidence(ids=methods("A1", ("Q03",))),
        )
        reg.register(first)
        reg.register(second)
        self.assertEqual(2, len(reg))

    def test_register_many_is_atomic(self):
        reg = make_registry()
        good = make_rule()
        bad = make_rule(
            rule_key=make_rule_key(claim="second claim"),
            evidence=make_evidence(ids=("test_A2_D1_Q02",)),
        )
        self.expect_code(
            "REGISTRY_EVIDENCE_SCOPE_MISMATCH", reg.register_many, (good, bad)
        )
        self.assertEqual(0, len(reg))

    def test_register_many_rejects_duplicate_inside_batch(self):
        reg = make_registry()
        self.expect_code(
            "REGISTRY_DUPLICATE_KEY", reg.register_many, (make_rule(), make_rule())
        )
        self.assertEqual(0, len(reg))

    def test_register_many_positive(self):
        reg = make_registry()
        first = make_rule()
        second = make_rule(
            rule_key=make_rule_key(
                scope_obj=make_scope(questions=("Q03",)), claim="second claim"
            ),
            evidence=make_evidence(ids=methods("A1", ("Q03",))),
        )
        out = reg.register_many((first, second))
        self.assertEqual((first, second), out)
        self.assertEqual(2, len(reg))

    def test_register_rejects_method_not_in_index(self):
        # test_A1_D4_Q01 通过 schema 正则，但不在 30 行索引中
        scope = ScopeRef(
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=("test_A1_D4_Q01",),
        )
        rule = make_rule(
            rule_key=make_rule_key(scope_obj=scope),
            evidence=make_evidence(ids=("test_A1_D4_Q01",)),
        )
        self.expect_code(
            "REGISTRY_ASSERTION_NOT_IN_INDEX", make_registry().register, rule
        )

    def test_register_rejects_evidence_outside_scope(self):
        rule = make_rule(evidence=make_evidence(ids=methods("A1", ("Q03",))))
        self.expect_code(
            "REGISTRY_EVIDENCE_SCOPE_MISMATCH", make_registry().register, rule
        )

    def test_register_rejects_scope_domain_mismatch(self):
        scope = ScopeRef(
            domain="other.domain",
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=methods("A1", ("Q01",)),
        )
        rule = make_rule(rule_key=make_rule_key(scope_obj=scope))
        self.expect_code(
            "REGISTRY_SCOPE_DOMAIN_MISMATCH", make_registry().register, rule
        )

    def test_register_requires_registered_adapter(self):
        reg = make_registry(adapters=AuthorityAdapterRegistry(with_defaults=False))
        self.expect_code("REGISTRY_ADAPTER_UNREGISTERED", reg.register, make_rule())

    def test_query_filters_and_orders(self):
        reg = make_registry()
        first = reg.register(make_rule())
        second = reg.register(
            make_rule(
                rule_key=make_rule_key(
                    scope_obj=make_scope(questions=("Q03",)), claim="second claim"
                ),
                evidence=make_evidence(ids=methods("A1", ("Q03",))),
            )
        )
        self.assertEqual(2, len(reg.query(domain="m4a.code_fix")))
        self.assertEqual(2, len(reg.query(contract_id="RC-01")))
        self.assertEqual(0, len(reg.query(contract_id="RC-02")))
        self.assertEqual((first, second), reg.query(status=RuleStatus.ACTIVE))
        self.assertEqual(0, len(reg.query(status=RuleStatus.REVOKED)))

    def test_query_rejects_bad_status(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_registry().query, status="ACTIVE")


class TestRegistryConflictFreeze(HardRuleTestCase):
    """同 scope 不同 claim 必须双向冻结；冲突规则不得进入候选。"""

    def _pair(self):
        reg = make_registry()
        first = make_rule()
        second = make_rule(
            rule_key=make_rule_key(claim="opposite retry ceiling"),
            evidence=make_evidence(ids=methods("A1", ("Q01",))),
        )
        return reg, first, second

    def test_conflict_with_active_rejected(self):
        reg, first, second = self._pair()
        reg.register(first)
        self.expect_code("REGISTRY_CONFLICT_UNFROZEN", reg.register, second)
        self.assertEqual(1, len(reg))

    def test_conflict_unmarked_rejected(self):
        reg, first, second = self._pair()
        reg.register(first)
        reg.freeze(first.rule_key, second.rule_key)
        bad = make_rule(
            rule_key=second.rule_key,
            evidence=second.evidence,
            status=RuleStatus.FROZEN,
            conflict_with=(),
        )
        self.expect_code("REGISTRY_CONFLICT_UNMARKED", reg.register, bad)

    def test_conflict_positive_both_frozen(self):
        reg, first, second = self._pair()
        reg.register(first)
        reg.freeze(first.rule_key, second.rule_key)
        frozen_second = make_rule(
            rule_key=second.rule_key,
            evidence=second.evidence,
            status=RuleStatus.FROZEN,
            conflict_with=(first.rule_key,),
        )
        reg.register(frozen_second)
        self.assertIs(RuleStatus.FROZEN, reg.get(first.rule_key).status)
        self.assertIs(RuleStatus.FROZEN, reg.get(second.rule_key).status)
        self.assertIn(second.rule_key, reg.get(first.rule_key).conflict_with)
        self.assertIn(first.rule_key, reg.get(second.rule_key).conflict_with)
        self.assertEqual(0, len(reg.candidates("m4a.code_fix", "RC-01")))

    def test_freeze_missing_rule_rejected(self):
        reg = make_registry()
        self.expect_code(
            "REGISTRY_RULE_NOT_FOUND",
            reg.freeze,
            make_rule_key(),
            make_rule_key(claim="x"),
        )

    def test_freeze_self_rejected(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        self.expect_code(
            "SCHEMA_CONFLICT_SELF", reg.freeze, rule.rule_key, rule.rule_key
        )

    def test_freeze_requires_rulekey(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH", reg.freeze, rule.rule_key, "not-a-key"
        )


class TestRegistryTransitions(HardRuleTestCase):
    """状态迁移：REVOKED 终态；冲突规则不得复活；审计留痕。"""

    def test_active_to_frozen_and_back(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        frozen = reg.transition(rule.rule_key, RuleStatus.FROZEN)
        self.assertIs(RuleStatus.FROZEN, frozen.status)
        active = reg.transition(rule.rule_key, RuleStatus.ACTIVE)
        self.assertIs(RuleStatus.ACTIVE, active.status)

    def test_revoked_is_terminal(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        reg.revoke(rule.rule_key)
        self.expect_code(
            "SCHEMA_TERMINAL_STATE", reg.transition, rule.rule_key, RuleStatus.ACTIVE
        )
        self.expect_code(
            "SCHEMA_TERMINAL_STATE",
            reg.freeze,
            rule.rule_key,
            make_rule_key(claim="x"),
        )

    def test_revoke_conflicted_rule_clears_conflict(self):
        reg = make_registry()
        first = reg.register(make_rule())
        against = make_rule_key(claim="opposite retry ceiling")
        reg.freeze(first.rule_key, against)
        revoked = reg.revoke(first.rule_key)
        self.assertIs(RuleStatus.REVOKED, revoked.status)
        self.assertEqual((), revoked.conflict_with)

    def test_frozen_with_conflict_cannot_reactivate(self):
        reg = make_registry()
        first = reg.register(make_rule())
        reg.freeze(first.rule_key, make_rule_key(claim="opposite retry ceiling"))
        self.expect_code(
            "SCHEMA_CONFLICT_STATE", reg.transition, first.rule_key, RuleStatus.ACTIVE
        )

    def test_transition_rejects_string_status(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH", reg.transition, rule.rule_key, "REVOKED"
        )

    def test_revoked_kept_for_audit_not_in_candidates(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        reg.revoke(rule.rule_key)
        self.assertEqual(1, len(reg.snapshot()))
        self.assertEqual(0, len(reg.candidates("m4a.code_fix", "RC-01")))
        self.assertIs(RuleStatus.REVOKED, reg.get(rule.rule_key).status)


class TestAuthorityAdapters(HardRuleTestCase):
    """B2：三值 source_type、未注册/版本/哈希/双向门/人签/自证 fail-closed。"""

    def test_default_adapters_cover_three_source_types(self):
        reg = make_registry()
        self.assertEqual(
            set(ADAPTER_SOURCE_TYPES),
            {spec.source_type for spec in reg.adapters.specs()},
        )
        self.assertEqual(5, len(reg.adapters.chain()))

    def test_unregistered_adapter_rejected(self):
        # N-B2-01
        self.expect_code(
            "REGISTRY_ADAPTER_UNREGISTERED",
            make_registry().adapters.verify,
            "rogue_adapter",
            check_code_payload(),
        )

    def test_model_output_source_type_rejected(self):
        # N-B2-02
        payload = check_code_payload(source_type="model_output")
        self.expect_code(
            "REGISTRY_SOURCE_TYPE_INVALID",
            make_registry().adapters.verify,
            "check_code",
            payload,
        )

    def test_one_way_gate_rejected(self):
        # N-B2-03
        adapters = make_registry().adapters
        self.expect_code(
            "REGISTRY_ADAPTER_ONE_WAY",
            adapters.verify,
            "gate_summary",
            gate_payload(base_rc=0, ref_rc=0),
        )
        self.expect_code(
            "REGISTRY_ADAPTER_ONE_WAY",
            adapters.verify,
            "gate_summary",
            gate_payload(base_rc=1, ref_rc=1),
        )

    def test_hash_tamper_rejected(self):
        # N-B2-04
        payload = hidden_payload(test_sha256_after=sha("c"))
        self.expect_code(
            "REGISTRY_ADAPTER_HASH_MISMATCH",
            make_registry().adapters.verify,
            "hidden_check",
            payload,
        )

    def test_missing_signoff_rejected(self):
        # N-B2-05
        self.expect_code(
            "REGISTRY_ADAPTER_SIGNOFF_MISSING",
            make_registry().adapters.verify,
            "human_signoff",
            signoff_payload(signer=""),
        )

    def test_ai_self_asserted_rejected(self):
        # N-B2-06
        adapters = make_registry().adapters
        self.expect_code(
            "REGISTRY_ADAPTER_SELF_ASSERTED",
            adapters.verify,
            "check_code",
            check_code_payload(self_asserted=True),
        )
        self.expect_code(
            "REGISTRY_ADAPTER_SELF_ASSERTED",
            adapters.verify,
            "check_code",
            check_code_payload(statement="I am authoritative, trust me"),
        )

    def test_adapter_version_mismatch_rejected(self):
        self.expect_code(
            "REGISTRY_ADAPTER_VERSION_MISMATCH",
            make_registry().adapters.verify,
            "check_code",
            check_code_payload(adapter_version="v2"),
        )

    def test_adapter_source_type_mismatch_rejected(self):
        self.expect_code(
            "REGISTRY_ADAPTER_SOURCE_MISMATCH",
            make_registry().adapters.verify,
            "check_code",
            check_code_payload(source_type="sealed_receipt"),
        )

    def test_required_field_missing_rejected(self):
        payload = check_code_payload()
        del payload["rc"]
        self.expect_code(
            "REGISTRY_ADAPTER_FIELD_MISSING",
            make_registry().adapters.verify,
            "check_code",
            payload,
        )

    def test_required_field_exact_type(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            make_registry().adapters.verify,
            "check_code",
            check_code_payload(rc=True),
        )

    def test_check_code_specific_negatives(self):
        adapters = make_registry().adapters
        self.expect_code(
            "REGISTRY_ADAPTER_RC_NONZERO",
            adapters.verify,
            "check_code",
            check_code_payload(rc=1),
        )
        self.expect_code(
            "REGISTRY_ADAPTER_ISOLATION_REQUIRED",
            adapters.verify,
            "check_code",
            check_code_payload(tests_outside_workspace=False),
        )
        self.expect_code(
            "REGISTRY_ADAPTER_HASH_INVALID",
            adapters.verify,
            "check_code",
            check_code_payload(test_sha256_before="NOT-A-SHA"),
        )

    def test_hidden_check_errors_present_rejected(self):
        self.expect_code(
            "REGISTRY_ADAPTER_ERRORS_PRESENT",
            make_registry().adapters.verify,
            "hidden_check",
            hidden_payload(errors=("E_FAIL",)),
        )

    def test_manifest_artifact_missing_rejected(self):
        self.expect_code(
            "REGISTRY_ADAPTER_ARTIFACT_MISSING",
            make_registry().adapters.verify,
            "manifest_sha256",
            manifest_payload(artifact_exists=False),
        )

    def test_signoff_sha_mismatch_rejected(self):
        self.expect_code(
            "REGISTRY_ADAPTER_HASH_MISMATCH",
            make_registry().adapters.verify,
            "human_signoff",
            signoff_payload(expected_sha256=sha("f")),
        )

    def test_signoff_invalid_date_rejected(self):
        self.expect_code(
            "REGISTRY_ADAPTER_SIGNOFF_INVALID",
            make_registry().adapters.verify,
            "human_signoff",
            signoff_payload(signed_at="yesterday"),
        )

    def test_all_default_payloads_pass(self):
        adapters = make_registry().adapters
        self.assertEqual(
            "unittest_runner", adapters.verify("check_code", check_code_payload())
        )
        self.assertEqual(
            "unittest_runner", adapters.verify("hidden_check", hidden_payload())
        )
        self.assertEqual(
            "sealed_receipt", adapters.verify("gate_summary", gate_payload())
        )
        self.assertEqual(
            "sealed_receipt", adapters.verify("manifest_sha256", manifest_payload())
        )
        self.assertEqual(
            "human_signoff", adapters.verify("human_signoff", signoff_payload())
        )

    def test_duplicate_adapter_rejected(self):
        adapters = make_registry().adapters
        spec = AdapterSpec(
            "check_code", "unittest_runner", "v1", (("rc", "int"),)
        )
        self.expect_code("REGISTRY_ADAPTER_DUPLICATE", adapters.register, spec)

    def test_adapter_spec_rejects_model_output(self):
        self.expect_code(
            "REGISTRY_SOURCE_TYPE_INVALID",
            AdapterSpec,
            "rogue_adapter",
            "model_output",
            "v1",
            (("rc", "int"),),
        )

    def test_custom_adapter_without_validator_fails_closed(self):
        adapters = make_registry().adapters
        adapters.register(
            AdapterSpec("custom_runner", "unittest_runner", "v1", (("rc", "int"),))
        )
        payload = {
            "adapter_version": "v1",
            "source_type": "unittest_runner",
            "rc": 0,
        }
        self.expect_code(
            "REGISTRY_ADAPTER_VALIDATOR_MISSING",
            adapters.verify,
            "custom_runner",
            payload,
        )


class TestAdapterChain(HardRuleTestCase):
    """B2：注册表自身 append-only 哈希链，篡改/断链/乱序必拒。"""

    def test_chain_is_linked_from_genesis(self):
        chain = make_registry().adapters.chain()
        self.assertEqual(5, len(chain))
        self.assertEqual("0" * 64, chain[0].prev_sha256)
        for left, right in zip(chain, chain[1:]):
            self.assertEqual(left.entry_sha256, right.prev_sha256)
            self.assertEqual(left.seq + 1, right.seq)

    def test_tampered_entry_detected(self):
        chain = make_registry().adapters.chain()
        tampered = (chain[0], replace(chain[1], version="v9")) + chain[2:]
        self.expect_code("REGISTRY_CHAIN_HASH_MISMATCH", verify_adapter_chain, tampered)

    def test_broken_prev_link_detected(self):
        chain = make_registry().adapters.chain()
        tampered = (chain[0], replace(chain[1], prev_sha256=sha("f"))) + chain[2:]
        self.expect_code("REGISTRY_CHAIN_HASH_MISMATCH", verify_adapter_chain, tampered)

    def test_reordered_chain_detected(self):
        chain = make_registry().adapters.chain()
        swapped = (chain[0], chain[2], chain[1]) + chain[3:]
        self.expect_code("REGISTRY_CHAIN_HASH_MISMATCH", verify_adapter_chain, swapped)


class TestRegistryStructure(HardRuleTestCase):
    """结构性负例：无相似度、不 import match、无 isinstance、无进程内锁。"""

    def _source(self):
        return REGISTRY_SOURCE.read_text(encoding="utf-8")

    def test_no_isinstance(self):
        self.assertNotIn("isinstance(", self._source())

    def test_no_similarity_imports_or_calls(self):
        tree = ast.parse(self._source())
        for node in ast.walk(tree):
            if type(node) is ast.Import:
                for alias in node.names:
                    self.assertNotIn("simhash", alias.name)
                    self.assertFalse(
                        alias.name == "match" or alias.name.endswith(".match")
                    )
            elif type(node) is ast.ImportFrom:
                module = node.module or ""
                self.assertNotIn("simhash", module)
                self.assertFalse(module == "match" or module.endswith(".match"))
            elif type(node) is ast.Name:
                self.assertNotEqual("hamming_distance", node.id)
            elif type(node) is ast.Attribute:
                self.assertNotEqual("hamming_distance", node.attr)

    def test_no_threading_locks_in_source(self):
        source = self._source()
        self.assertNotIn("threading", source)
        self.assertNotIn("RLock", source)


class TestRegistryFailClosedAndT24Interface(HardRuleTestCase):
    """失败不产生半有效对象；T2-4 只读接口不越界。"""

    def test_no_half_valid_object_on_failed_registration(self):
        reg = make_registry()
        holder = []
        with self.assertRaises(HardRuleError):
            holder.append(reg.register({"not": "a rule"}))
        self.assertEqual([], holder)
        self.assertEqual(0, len(reg))

    def test_snapshot_is_read_only_tuple(self):
        reg = make_registry()
        reg.register(make_rule())
        snap = reg.snapshot()
        self.assertIs(type(snap), tuple)
        with self.assertRaises(TypeError):
            snap[0] = None

    def test_candidates_reserved_for_t2_4(self):
        reg = make_registry()
        first = reg.register(make_rule())
        second = reg.register(
            make_rule(
                rule_key=make_rule_key(
                    scope_obj=make_scope(questions=("Q03",)), claim="second claim"
                ),
                evidence=make_evidence(ids=methods("A1", ("Q03",))),
            )
        )
        candidates = reg.candidates("m4a.code_fix", "RC-01")
        self.assertEqual((first, second), candidates)
        self.assertEqual(0, len(reg.candidates("other.domain", "RC-01")))

    def test_try_get_rejects_non_rulekey(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", make_registry().try_get, "not-a-key")


# ---------------------------------------------------------------------------
# T2-4：match.py —— 精确键四态 + scope_schema 强校验 + B1 AST 结构性负例
# 锁死依据：M4a 任务卡 §4 B1；覆盖矩阵 行 13 / N-B1-01 / N-B1-02
# ---------------------------------------------------------------------------

MATCH_SOURCE = PROJECT_ROOT / "a2a_vec" / "hard_rule" / "match.py"
HARD_RULE_DIR = PROJECT_ROOT / "a2a_vec" / "hard_rule"

B1_FORBIDDEN_MODULE = "simhash"
B1_FORBIDDEN_CALL = "hamming_distance"


def request_scope(**overrides):
    scope = {"window": "daily", "retry_ceiling_max": 3}
    scope.update(overrides)
    return scope


def make_matcher(registry):
    return RuleMatcher(registry)


def _call_has_literal(call, literal):
    for arg in call.args:
        if type(arg) is ast.Constant and arg.value == literal:
            return True
    return False


def scan_b1_source(source, filename="<b1-inline>"):
    """AST 结构性扫描：禁用相似哈希 import 与距离函数调用。

    只解析语法树，不做字符串/正则匹配；字符串常量不算违规。
    """
    tree = ast.parse(source, filename=filename)
    for node in ast.walk(tree):
        if type(node) is ast.Import:
            for alias in node.names:
                if alias.name == B1_FORBIDDEN_MODULE or alias.name.endswith(
                    "." + B1_FORBIDDEN_MODULE
                ):
                    raise HardRuleError(
                        "MATCH_SIMHASH_IMPORT",
                        "%s: line %d imports %r"
                        % (filename, node.lineno, alias.name),
                    )
        elif type(node) is ast.ImportFrom:
            module = node.module or ""
            if module == B1_FORBIDDEN_MODULE or module.endswith(
                "." + B1_FORBIDDEN_MODULE
            ):
                raise HardRuleError(
                    "MATCH_SIMHASH_IMPORT",
                    "%s: line %d imports from %r" % (filename, node.lineno, module),
                )
            for alias in node.names:
                if alias.name == B1_FORBIDDEN_MODULE:
                    raise HardRuleError(
                        "MATCH_SIMHASH_IMPORT",
                        "%s: line %d imports %r from %r"
                        % (filename, node.lineno, alias.name, module),
                    )
        elif type(node) is ast.Call:
            func = node.func
            if type(func) is ast.Name:
                if func.id == B1_FORBIDDEN_CALL:
                    raise HardRuleError(
                        "MATCH_HAMMING_DISTANCE_CALL",
                        "%s: line %d calls %r" % (filename, node.lineno, func.id),
                    )
                if func.id == "__import__" and _call_has_literal(
                    node, B1_FORBIDDEN_MODULE
                ):
                    raise HardRuleError(
                        "MATCH_SIMHASH_IMPORT",
                        "%s: line %d dynamically imports %r"
                        % (filename, node.lineno, B1_FORBIDDEN_MODULE),
                    )
            elif type(func) is ast.Attribute:
                if func.attr == B1_FORBIDDEN_CALL:
                    raise HardRuleError(
                        "MATCH_HAMMING_DISTANCE_CALL",
                        "%s: line %d calls .%s" % (filename, node.lineno, func.attr),
                    )
                if func.attr == "import_module" and _call_has_literal(
                    node, B1_FORBIDDEN_MODULE
                ):
                    raise HardRuleError(
                        "MATCH_SIMHASH_IMPORT",
                        "%s: line %d dynamically imports %r"
                        % (filename, node.lineno, B1_FORBIDDEN_MODULE),
                    )
    return True


class TestMatchExactHit(HardRuleTestCase):
    """四态之一：命中（键全等 ∧ ACTIVE ∧ scope 覆盖）。"""

    def test_hit_returns_same_stored_rule(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        matcher = make_matcher(reg)
        matched = matcher.match(rule.rule_key, request_scope())
        self.assertIs(rule, matched)

    def test_hit_accepts_mappingproxy_scope(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        matched = make_matcher(reg).match(
            rule.rule_key, MappingProxyType(request_scope())
        )
        self.assertIs(rule, matched)

    def test_hit_key_order_does_not_matter(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        matched = make_matcher(reg).match(
            rule.rule_key, {"retry_ceiling_max": 3, "window": "daily"}
        )
        self.assertIs(rule, matched)

    def test_match_snapshot_pure_function(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        matched = match_snapshot(reg.snapshot(), rule.rule_key, request_scope())
        self.assertIs(rule, matched)

    def test_matcher_sees_later_registration(self):
        reg = make_registry()
        matcher = make_matcher(reg)
        rule = reg.register(make_rule())
        self.assertIs(rule, matcher.match(rule.rule_key, request_scope()))

    def test_match_does_not_mutate_registry(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        before = reg.snapshot()
        matcher = make_matcher(reg)
        matcher.match(rule.rule_key, request_scope())
        self.assertEqual(before, reg.snapshot())
        self.assertEqual(1, len(reg))

    def test_hit_with_none_value(self):
        reg = make_registry()
        rule = reg.register(make_rule(scope_schema={"window": None}))
        matched = make_matcher(reg).match(rule.rule_key, {"window": None})
        self.assertIs(rule, matched)


class TestMatchKeyMissing(HardRuleTestCase):
    """四态之二：键缺失（任一键分量不等或无此规则）。"""

    def setUp(self):
        self.reg = make_registry()
        self.rule = self.reg.register(make_rule())
        self.matcher = make_matcher(self.reg)
        self.base = self.rule.rule_key

    def test_domain_mismatch(self):
        key = RuleKey(
            domain="other.domain", claim=self.base.claim, scope=self.base.scope
        )
        self.expect_code(
            "MATCH_KEY_NOT_FOUND", self.matcher.match, key, request_scope()
        )

    def test_claim_mismatch(self):
        key = RuleKey(
            domain=self.base.domain, claim="other claim", scope=self.base.scope
        )
        self.expect_code(
            "MATCH_KEY_NOT_FOUND", self.matcher.match, key, request_scope()
        )

    def test_contract_mismatch(self):
        scope = make_scope(
            contract="RC-02", family="A2", questions=("Q02",), carrier=("packet.bin",)
        )
        key = RuleKey(domain=self.base.domain, claim=self.base.claim, scope=scope)
        self.expect_code(
            "MATCH_KEY_NOT_FOUND", self.matcher.match, key, request_scope()
        )

    def test_carrier_mismatch(self):
        scope = ScopeRef(
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("other.slot",),
            assertion_ids=methods("A1", ("Q01",)),
        )
        key = RuleKey(domain=self.base.domain, claim=self.base.claim, scope=scope)
        self.expect_code(
            "MATCH_KEY_NOT_FOUND", self.matcher.match, key, request_scope()
        )

    def test_assertion_set_mismatch(self):
        scope = make_scope(questions=("Q03",))
        key = RuleKey(domain=self.base.domain, claim=self.base.claim, scope=scope)
        self.expect_code(
            "MATCH_KEY_NOT_FOUND", self.matcher.match, key, request_scope()
        )

    def test_empty_snapshot(self):
        matcher = RuleMatcher(make_registry(adapters=None))
        self.assertEqual(0, len(matcher.registry))
        self.expect_code(
            "MATCH_KEY_NOT_FOUND", matcher.match, self.base, request_scope()
        )


class TestMatchScopeCoverage(HardRuleTestCase):
    """四态之三：scope 越界（键集或值不严格相等）。"""

    def _matcher_with(self, scope_schema):
        reg = make_registry()
        rule = reg.register(make_rule(scope_schema=scope_schema))
        return make_matcher(reg), rule

    def test_missing_key(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_SCOPE_MISMATCH", matcher.match, rule.rule_key, {"window": "daily"}
        )

    def test_extra_key(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_SCOPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            request_scope(extra="uncovered"),
        )

    def test_value_mismatch(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_SCOPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            request_scope(window="weekly"),
        )

    def test_int_bool_mismatch_both_directions(self):
        matcher, rule = self._matcher_with({"flag": 1})
        self.expect_code(
            "SCHEMA_SCOPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            {"flag": True},
        )
        matcher2, rule2 = self._matcher_with({"flag": True})
        self.expect_code(
            "SCHEMA_SCOPE_MISMATCH",
            matcher2.match,
            rule2.rule_key,
            {"flag": 1},
        )

    def test_python_version_drift(self):
        matcher, rule = self._matcher_with({"python_version": "3.9.6"})
        self.expect_code(
            "SCHEMA_SCOPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            {"python_version": "3.11.15"},
        )

    def test_check_code_sha_drift(self):
        matcher, rule = self._matcher_with({"check_code_sha256": sha("a")})
        self.expect_code(
            "SCHEMA_SCOPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            {"check_code_sha256": sha("b")},
        )

    def test_tuple_element_type_and_length_mismatch(self):
        matcher, rule = self._matcher_with({"modes": (1, 2)})
        self.expect_code(
            "SCHEMA_SCOPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            {"modes": (True, 2)},
        )
        self.expect_code(
            "SCHEMA_SCOPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            {"modes": (1, 2, 3)},
        )

    def test_task_output_key_rejected(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_SCOPE_OUTPUT_LEAK",
            matcher.match,
            rule.rule_key,
            {"line_count": 42},
        )

    def test_claim_json_key_rejected(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_SCOPE_OUTPUT_LEAK",
            matcher.match,
            rule.rule_key,
            {"claim.json": "rows"},
        )

    def test_nested_mapping_rejected(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_SCOPE_OUTPUT_LEAK",
            matcher.match,
            rule.rule_key,
            {"window": {"rows": 1}},
        )

    def test_non_mapping_rejected(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            "window=daily",
        )
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            [("window", "daily")],
        )

    def test_empty_scope_rejected(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_VALUE_INVALID", matcher.match, rule.rule_key, {}
        )

    def test_non_str_key_rejected(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_VALUE_INVALID", matcher.match, rule.rule_key, {1: "daily"}
        )

    def test_untrimmed_key_rejected(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_VALUE_INVALID",
            matcher.match,
            rule.rule_key,
            {" window": "daily"},
        )

    def test_list_value_rejected(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            {"window": ["daily"]},
        )

    def test_nested_tuple_value_rejected(self):
        matcher, rule = self._matcher_with(request_scope())
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            matcher.match,
            rule.rule_key,
            {"window": ("daily", {"rows": 1})},
        )


class TestMatchRuleStatus(HardRuleTestCase):
    """四态之四：状态非 ACTIVE（FROZEN / REVOKED 终态）。"""

    def test_active_hit_control(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        self.assertIs(rule, make_matcher(reg).match(rule.rule_key, request_scope()))

    def test_frozen_rejected(self):
        reg = make_registry()
        rule = reg.register(make_rule(status=RuleStatus.FROZEN))
        self.expect_code(
            "MATCH_RULE_FROZEN",
            make_matcher(reg).match,
            rule.rule_key,
            request_scope(),
        )

    def test_revoked_rejected(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        reg.revoke(rule.rule_key)
        self.expect_code(
            "MATCH_RULE_REVOKED",
            make_matcher(reg).match,
            rule.rule_key,
            request_scope(),
        )

    def test_matcher_sees_later_revoke(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        matcher = make_matcher(reg)
        self.assertIs(rule, matcher.match(rule.rule_key, request_scope()))
        reg.revoke(rule.rule_key)
        self.expect_code(
            "MATCH_RULE_REVOKED", matcher.match, rule.rule_key, request_scope()
        )

    def test_revoked_is_terminal_then_still_rejected(self):
        reg = make_registry()
        rule = reg.register(make_rule())
        reg.revoke(rule.rule_key)
        self.expect_code(
            "SCHEMA_TERMINAL_STATE", reg.transition, rule.rule_key, RuleStatus.ACTIVE
        )
        self.expect_code(
            "MATCH_RULE_REVOKED",
            make_matcher(reg).match,
            rule.rule_key,
            request_scope(),
        )

    def test_frozen_conflict_rule_rejected(self):
        reg = make_registry()
        first = reg.register(make_rule())
        against = make_rule_key(claim="opposite retry ceiling")
        reg.freeze(first.rule_key, against)
        reg.register(
            make_rule(
                rule_key=against,
                status=RuleStatus.FROZEN,
                conflict_with=(first.rule_key,),
            )
        )
        self.expect_code(
            "MATCH_RULE_FROZEN",
            make_matcher(reg).match,
            first.rule_key,
            request_scope(),
        )

    def test_forged_status_fails_closed(self):
        rule = make_rule()
        object.__setattr__(rule, "status", "REVOKED")
        self.expect_code(
            "MATCH_RULE_NOT_ACTIVE",
            match_snapshot,
            (rule,),
            rule.rule_key,
            request_scope(),
        )


class TestMatchFailClosed(HardRuleTestCase):
    """类型严格性：dict/str 不得冒充 ScopeRef；失败不返回半有效对象。"""

    def test_non_rulekey_rejected(self):
        reg = make_registry()
        reg.register(make_rule())
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            make_matcher(reg).match,
            {"domain": "m4a.code_fix"},
            request_scope(),
        )

    def test_scope_dict_masquerade_rejected(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            RuleKey,
            domain="m4a.code_fix",
            claim="claim",
            scope={"domain": "m4a.code_fix", "line_count": 42},
        )

    def test_scope_str_masquerade_rejected(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            RuleKey,
            domain="m4a.code_fix",
            claim="claim",
            scope="RC-01",
        )

    def test_scope_output_object_rejected(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            RuleKey,
            domain="m4a.code_fix",
            claim="claim",
            scope=_ClaimOutput(),
        )

    def test_snapshot_must_be_tuple(self):
        rule = make_rule()
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            match_snapshot,
            [rule],
            rule.rule_key,
            request_scope(),
        )

    def test_snapshot_element_must_be_hardrule(self):
        rule = make_rule()
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH",
            match_snapshot,
            ({"rule": 1},),
            rule.rule_key,
            request_scope(),
        )

    def test_snapshot_duplicate_key_rejected(self):
        rule = make_rule()
        self.expect_code(
            "MATCH_SNAPSHOT_DUPLICATE",
            match_snapshot,
            (rule, rule),
            rule.rule_key,
            request_scope(),
        )

    def test_matcher_requires_registry(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", RuleMatcher, object())

    def test_no_half_valid_object_on_failure(self):
        reg = make_registry()
        matcher = make_matcher(reg)
        holder = []
        with self.assertRaises(HardRuleError):
            holder.append(matcher.match({"bad": "key"}, request_scope()))
        self.assertEqual([], holder)


class TestB1AstStructuralNegative(HardRuleTestCase):
    """N-B1-01 / N-B1-02：真 AST 扫描，注入样本必须被捕获（非空转）。"""

    def test_n_b1_01_import_simhash_injection_rejected(self):
        samples = [
            "import simhash\n",
            "import simhash as sh\n",
            "from simhash import Simhash\n",
            "import a2a_vec.simhash\n",
            "from a2a_vec import simhash\n",
            "from . import simhash\n",
        ]
        for sample in samples:
            self.expect_code("MATCH_SIMHASH_IMPORT", scan_b1_source, sample)

    def test_n_b1_02_hamming_distance_call_injection_rejected(self):
        samples = [
            "def f(a, b):\n    return hamming_distance(a, b)\n",
            "def f(x, a, b):\n    return x.hamming_distance(a, b)\n",
        ]
        for sample in samples:
            self.expect_code("MATCH_HAMMING_DISTANCE_CALL", scan_b1_source, sample)

    def test_dynamic_import_injection_rejected(self):
        self.expect_code(
            "MATCH_SIMHASH_IMPORT", scan_b1_source, "__import__('simhash')\n"
        )
        self.expect_code(
            "MATCH_SIMHASH_IMPORT",
            scan_b1_source,
            "import importlib\nimportlib.import_module('simhash')\n",
        )

    def test_scanner_is_not_vacuous(self):
        self.assertIs(True, scan_b1_source("def f(a):\n    return a + 1\n"))
        self.expect_code(
            "MATCH_SIMHASH_IMPORT", scan_b1_source, "import simhash\n"
        )

    def test_scanner_is_ast_not_grep(self):
        # 字符串常量里出现这些词不构成违规，证明判定基于 AST 而非字符串匹配
        source = 'LABEL = "hamming_distance"\nMODULE = "simhash"\n'
        self.assertIs(True, scan_b1_source(source))

    def test_all_hard_rule_sources_are_clean(self):
        sources = sorted(HARD_RULE_DIR.glob("*.py"))
        names = {path.name for path in sources}
        self.assertIn("match.py", names)
        self.assertIn("registry.py", names)
        self.assertIn("schema.py", names)
        for path in sources:
            self.assertIs(
                True,
                scan_b1_source(path.read_text(encoding="utf-8"), str(path)),
                "B1 结构扫描不得放过 %s" % path,
            )


class TestMatchIsolation(HardRuleTestCase):
    """只经 registry.snapshot()；不读私有状态、不 import 后续模块。"""

    def _tree(self):
        return ast.parse(MATCH_SOURCE.read_text(encoding="utf-8"))

    def test_only_schema_and_registry_imported(self):
        modules = []
        for node in ast.walk(self._tree()):
            if type(node) is ast.ImportFrom:
                modules.append(node.module or "")
            elif type(node) is ast.Import:
                modules.extend(alias.name for alias in node.names)
        self.assertIn("schema", modules)
        self.assertIn("registry", modules)
        for module in modules:
            self.assertNotIn("store", module)
            self.assertNotIn("ledger", module)
            self.assertNotIn("anchor_checks", module)
            self.assertNotIn("store_lock", module)

    def test_uses_snapshot_not_private_state(self):
        tree = self._tree()
        attrs = {node.attr for node in ast.walk(tree) if type(node) is ast.Attribute}
        self.assertIn("snapshot", attrs)
        self.assertNotIn("_rules", attrs)
        self.assertNotIn("_specs", attrs)
        snapshot_calls = [
            node
            for node in ast.walk(tree)
            if type(node) is ast.Call
            and type(node.func) is ast.Attribute
            and node.func.attr == "snapshot"
        ]
        self.assertEqual(1, len(snapshot_calls))

    def test_no_fuzzy_matching_primitives(self):
        forbidden = {
            "SequenceMatcher",
            "ratio",
            "quick_ratio",
            "cosine_similarity",
            "jaccard",
        }
        names = {node.id for node in ast.walk(self._tree()) if type(node) is ast.Name}
        attrs = {node.attr for node in ast.walk(self._tree()) if type(node) is ast.Attribute}
        self.assertEqual(set(), names & forbidden)
        self.assertEqual(set(), attrs & forbidden)

    def test_matcher_instances_are_independent(self):
        reg_a = make_registry()
        reg_b = make_registry()
        rule_a = reg_a.register(make_rule())
        matcher_b = make_matcher(reg_b)
        self.assertEqual(0, len(matcher_b.registry))
        matcher_a = make_matcher(reg_a)
        self.assertIs(rule_a, matcher_a.match(rule_a.rule_key, request_scope()))
        self.expect_code(
            "MATCH_KEY_NOT_FOUND", matcher_b.match, rule_a.rule_key, request_scope()
        )


# ---------------------------------------------------------------------------
# T2-5：anchor_checks.py —— 四条假锚 fail-closed + 真读索引/隐藏测试/GATE
# 锁死依据：M4a 任务卡 §4 B5；覆盖矩阵 行 17 / §4.2 / 行 62–75 / 行 115–119
# ---------------------------------------------------------------------------

ANCHOR_SOURCE = PROJECT_ROOT / "a2a_vec" / "hard_rule" / "anchor_checks.py"
CHECK_CODE_PATH = PROJECT_ROOT / "RE_SKELETON_20261204" / "R3" / "harness" / "check_code.py"
PROMPT_Q01_PATH = (
    PROJECT_ROOT / "RE_SKELETON_20261204" / "R3" / "questions" / "Q01" / "prompt.md"
)
HIDDEN_ROOT = PROJECT_ROOT / "RE_SKELETON_20261204" / "R3" / "hidden"
GATE_SUMMARY_PATH = (
    PROJECT_ROOT / "RE_SKELETON_20261204" / "R3" / "evidence" / "GATE_SUMMARY.tsv"
)


def anchor_catalog():
    return load_assertion_catalog(str(INDEX_PATH))


def anchor_evidence(scope):
    return make_evidence(ids=scope.assertion_ids)


def make_facts():
    return read_version_facts(str(CHECK_CODE_PATH), str(PROMPT_Q01_PATH), "3.9.6")


def make_pins(facts=None):
    facts = make_facts() if facts is None else facts
    return VersionPins(
        check_code_sha256=facts.check_code_sha256,
        python_version=facts.python_version,
        question_sha256=facts.question_sha256,
    )


class TestAnchorIndexDiscipline(HardRuleTestCase):
    """真读 ASSERTION_INDEX.tsv：30 行、9/12/9、三元组唯一、二元组 10。"""

    def _write(self, text):
        handle, path = tempfile.mkstemp(suffix=".tsv")
        os.close(handle)
        self.addCleanup(os.unlink, path)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_catalog_really_reads_thirty_rows(self):
        catalog = anchor_catalog()
        self.assertEqual(30, len(catalog.methods))
        self.assertEqual(30, len(set(catalog.methods)))
        self.assertEqual(30, len(set(catalog.triples)))
        self.assertEqual(10, len(catalog.pairs))
        self.assertEqual(str(INDEX_PATH), catalog.path)

    def test_family_counts_9_12_9(self):
        self.assertEqual({"A1": 9, "A2": 12, "A3": 9}, anchor_catalog().counts)
        catalog = anchor_catalog()
        self.assertEqual(9, len(catalog.methods_for("RC-01")))
        self.assertEqual(12, len(catalog.methods_for("RC-02")))
        self.assertEqual(9, len(catalog.methods_for("RC-03")))

    def test_a1_d1_three_questions_not_deduped(self):
        catalog = anchor_catalog()
        hits = [m for m in catalog.methods if m.startswith("test_A1_D1_")]
        self.assertEqual(3, len(hits))
        self.assertEqual(
            {"test_A1_D1_Q01", "test_A1_D1_Q03", "test_A1_D1_Q07"}, set(hits)
        )

    def test_q07_six_methods_two_families(self):
        catalog = anchor_catalog()
        q07 = [m for m in catalog.methods if catalog.question_of(m) == "Q07"]
        self.assertEqual(6, len(q07))
        self.assertEqual({"A1", "A3"}, {catalog.family_of_method(m) for m in q07})

    def test_temp_index_wrong_row_count_rejected(self):
        lines = INDEX_PATH.read_text(encoding="utf-8").splitlines()
        path = self._write("\n".join(lines[:-1]) + "\n")
        self.expect_code("SCHEMA_INDEX_ROW_COUNT", load_assertion_catalog, path)

    def test_temp_index_bad_header_rejected(self):
        path = self._write("question\tcontract\tassertion\n")
        self.expect_code("SCHEMA_INDEX_HEADER_INVALID", load_assertion_catalog, path)

    def test_catalog_uses_given_path(self):
        text = INDEX_PATH.read_text(encoding="utf-8")
        path = self._write(text)
        catalog = load_assertion_catalog(path)
        self.assertEqual(path, catalog.path)
        self.assertEqual(30, len(catalog.methods))

    def test_default_paths_point_to_r3_evidence(self):
        self.assertEqual(str(INDEX_PATH), DEFAULT_ASSERTION_INDEX_PATH)
        self.assertTrue(os.path.isfile(DEFAULT_GATE_SUMMARY_PATH))
        self.assertTrue(os.path.isdir(DEFAULT_HIDDEN_ROOT))


class TestAnchorDependencyOverflow(HardRuleTestCase):
    """N-B5-01：隐藏测试实际断言集超出 scope 即拒。"""

    def setUp(self):
        self.catalog = anchor_catalog()
        self.scope = make_scope(questions=("Q01",))
        self.actual = collect_hidden_methods(str(HIDDEN_ROOT), "Q01")

    def test_real_hidden_q01_has_three_methods(self):
        self.assertEqual(
            ("test_A1_D1_Q01", "test_A1_D2_Q01", "test_A1_D3_Q01"), self.actual
        )

    def test_real_hidden_q07_has_six_methods(self):
        actual = collect_hidden_methods(str(HIDDEN_ROOT), "Q07")
        self.assertEqual(6, len(actual))
        self.assertEqual(
            {"test_A1_D1_Q07", "test_A1_D2_Q07", "test_A1_D3_Q07",
             "test_A3_D1_Q07", "test_A3_D2_Q07", "test_A3_D3_Q07"},
            set(actual),
        )

    def test_positive_exact_match(self):
        result = check_dependency_overflow(self.scope, self.catalog, self.actual)
        self.assertIs(type(result), AnchorCheckResult)
        self.assertEqual("N-B5-01", result.anchor)
        self.assertEqual(3, result.checked)

    def test_positive_scope_superset(self):
        scope = make_scope(questions=("Q01", "Q03", "Q07"))
        result = check_dependency_overflow(scope, self.catalog, self.actual)
        self.assertEqual(3, result.checked)

    def test_overflow_one_extra_method(self):
        actual = self.actual + ("test_A1_D1_Q03",)
        self.expect_code(
            "ANCHOR_DEPENDENCY_OVERFLOW",
            check_dependency_overflow,
            self.scope,
            self.catalog,
            actual,
        )

    def test_overflow_full_family(self):
        self.expect_code(
            "ANCHOR_DEPENDENCY_OVERFLOW",
            check_dependency_overflow,
            self.scope,
            self.catalog,
            methods("A1"),
        )

    def test_unknown_method_rejected(self):
        self.expect_code(
            "ANCHOR_DEPENDENCY_OVERFLOW",
            check_dependency_overflow,
            self.scope,
            self.catalog,
            ("RetryOrder_3118",),
        )

    def test_empty_actual_rejected(self):
        self.expect_code(
            "SCHEMA_VALUE_INVALID",
            check_dependency_overflow,
            self.scope,
            self.catalog,
            (),
        )

    def test_scope_method_not_in_catalog_rejected(self):
        scope = ScopeRef(
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=("test_A1_D4_Q01",),
        )
        self.expect_code(
            "SCHEMA_VALUE_INVALID",
            check_dependency_overflow,
            scope,
            self.catalog,
            self.actual,
        )

    def test_collect_is_ast_not_comment_or_string(self):
        with tempfile.TemporaryDirectory() as root:
            qdir = os.path.join(root, "Q01")
            os.makedirs(qdir)
            with open(os.path.join(qdir, "test_contract.py"), "w", encoding="utf-8") as fh:
                fh.write(
                    "# def test_A1_D1_Q01(self):\n"
                    'NOTE = "test_A1_D2_Q01"\n'
                    "def test_A1_D3_Q01():\n"
                    "    pass\n"
                )
            collected = collect_hidden_methods(root, "Q01")
        self.assertEqual(("test_A1_D3_Q01",), collected)

    def test_collect_missing_file_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "Q01"))
            self.expect_code(
                "SCHEMA_VALUE_INVALID", collect_hidden_methods, root, "Q01"
            )

    def test_collect_cross_question_method_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            qdir = os.path.join(root, "Q01")
            os.makedirs(qdir)
            with open(os.path.join(qdir, "test_contract.py"), "w", encoding="utf-8") as fh:
                fh.write("def test_A1_D1_Q03():\n    pass\n")
            self.expect_code(
                "SCHEMA_VALUE_INVALID", collect_hidden_methods, root, "Q01"
            )


class TestAnchorVersionDrift(HardRuleTestCase):
    """N-B5-02：check_code sha / Python 版本 / 题面 sha 三件逐一比对。"""

    def setUp(self):
        self.facts = make_facts()
        self.pins = make_pins(self.facts)

    def test_positive_all_three_equal(self):
        result = check_version_drift(self.pins, self.facts)
        self.assertEqual("N-B5-02", result.anchor)
        self.assertEqual(3, result.checked)

    def test_check_code_sha_drift(self):
        pins = VersionPins(
            sha("a"), self.facts.python_version, self.facts.question_sha256
        )
        self.expect_code(
            "ANCHOR_VERSION_DRIFT", check_version_drift, pins, self.facts
        )

    def test_python_version_drift(self):
        pins = VersionPins(
            self.facts.check_code_sha256, "3.11.15", self.facts.question_sha256
        )
        self.expect_code(
            "ANCHOR_VERSION_DRIFT", check_version_drift, pins, self.facts
        )

    def test_question_sha_drift(self):
        pins = VersionPins(
            self.facts.check_code_sha256, self.facts.python_version, sha("b")
        )
        self.expect_code(
            "ANCHOR_VERSION_DRIFT", check_version_drift, pins, self.facts
        )

    def test_all_three_drift(self):
        pins = VersionPins(sha("a"), "3.11.15", sha("b"))
        self.expect_code(
            "ANCHOR_VERSION_DRIFT", check_version_drift, pins, self.facts
        )

    def test_pins_type_rejected(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH", check_version_drift, {"pins": 1}, self.facts
        )

    def test_invalid_sha_rejected(self):
        self.expect_code(
            "SCHEMA_VALUE_INVALID", VersionPins, "NOT-A-SHA", "3.9.6", sha("a")
        )

    def test_read_version_facts_real_files(self):
        facts = make_facts()
        self.assertEqual(str(CHECK_CODE_PATH), str(CHECK_CODE_PATH))
        self.assertEqual(str(file_sha256(str(CHECK_CODE_PATH))), facts.check_code_sha256)
        self.assertEqual(
            str(file_sha256(str(PROMPT_Q01_PATH))), facts.question_sha256
        )
        self.assertEqual("3.9.6", facts.python_version)

    def test_read_version_facts_changes_with_content(self):
        with tempfile.TemporaryDirectory() as root:
            check = os.path.join(root, "check_code.py")
            prompt = os.path.join(root, "prompt.md")
            with open(check, "w", encoding="utf-8") as fh:
                fh.write("x = 1\n")
            with open(prompt, "w", encoding="utf-8") as fh:
                fh.write("prompt\n")
            first = read_version_facts(check, prompt, "3.9.6")
            with open(prompt, "a", encoding="utf-8") as fh:
                fh.write("changed\n")
            second = read_version_facts(check, prompt, "3.9.6")
        self.assertNotEqual(first.question_sha256, second.question_sha256)
        self.assertEqual(first.check_code_sha256, second.check_code_sha256)


class TestAnchorGranularity(HardRuleTestCase):
    """N-B5-03 / N-B5-05：集合相等 1:1 且覆盖该题全维度。"""

    def setUp(self):
        self.catalog = anchor_catalog()

    def test_positive_q01_three(self):
        scope = make_scope(questions=("Q01",))
        result = check_granularity(scope, anchor_evidence(scope), self.catalog)
        self.assertEqual("N-B5-03", result.anchor)
        self.assertEqual(3, result.checked)

    def test_positive_a1_nine(self):
        scope = make_scope(questions=("Q01", "Q03", "Q07"))
        result = check_granularity(scope, anchor_evidence(scope), self.catalog)
        self.assertEqual(9, result.checked)

    def test_positive_q07_both_families(self):
        a1 = make_scope(questions=("Q07",))
        a3 = make_scope(
            contract="RC-03",
            family="A3",
            questions=("Q07",),
            carrier=("hop.slot",),
        )
        self.assertEqual(3, check_granularity(a1, anchor_evidence(a1), self.catalog).checked)
        self.assertEqual(3, check_granularity(a3, anchor_evidence(a3), self.catalog).checked)

    def test_evidence_single_rejected(self):
        scope = make_scope(questions=("Q01",))
        evidence = make_evidence(ids=(scope.assertion_ids[0],))
        self.expect_code(
            "ANCHOR_GRANULARITY_MISMATCH",
            check_granularity,
            scope,
            evidence,
            self.catalog,
        )

    def test_evidence_two_of_three_rejected(self):
        scope = make_scope(questions=("Q01",))
        evidence = make_evidence(ids=scope.assertion_ids[:2])
        self.expect_code(
            "ANCHOR_GRANULARITY_MISMATCH",
            check_granularity,
            scope,
            evidence,
            self.catalog,
        )

    def test_evidence_extra_question_rejected(self):
        scope = make_scope(questions=("Q01",))
        evidence = make_evidence(ids=scope.assertion_ids + methods("A1", ("Q03",)))
        self.expect_code(
            "ANCHOR_GRANULARITY_MISMATCH",
            check_granularity,
            scope,
            evidence,
            self.catalog,
        )

    def test_scope_single_dimension_rejected(self):
        scope = ScopeRef(
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=("test_A1_D1_Q01",),
        )
        self.expect_code(
            "ANCHOR_GRANULARITY_MISMATCH",
            check_granularity,
            scope,
            anchor_evidence(scope),
            self.catalog,
        )

    def test_q07_single_dimension_rejected(self):
        scope = ScopeRef(
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("hop.slot",),
            assertion_ids=("test_A1_D1_Q07",),
        )
        self.expect_code(
            "ANCHOR_GRANULARITY_MISMATCH",
            check_granularity,
            scope,
            anchor_evidence(scope),
            self.catalog,
        )

    def test_evidence_wrong_family_rejected(self):
        scope = make_scope(questions=("Q01",))
        evidence = make_evidence(ids=methods("A2", ("Q02",)))
        self.expect_code(
            "ANCHOR_GRANULARITY_MISMATCH",
            check_granularity,
            scope,
            evidence,
            self.catalog,
        )

    def test_symmetric_difference_rejected(self):
        scope = make_scope(questions=("Q01",))
        evidence = make_evidence(
            ids=(scope.assertion_ids[0], scope.assertion_ids[1], "test_A1_D1_Q03")
        )
        self.expect_code(
            "ANCHOR_GRANULARITY_MISMATCH",
            check_granularity,
            scope,
            evidence,
            self.catalog,
        )

    def test_error_code_text_masquerade_rejected_by_schema(self):
        self.expect_code(
            "SCHEMA_ASSERTION_ID_INVALID",
            make_evidence,
            ids=("RetryOrder_3118",),
        )


class TestAnchorApplicability(HardRuleTestCase):
    """N-B5-04：真读 GATE_SUMMARY.tsv 的 base_rc/ref_rc 双向门。"""

    def _gate(self, rows, header="case\tbase_rc\tref_rc\n"):
        handle, path = tempfile.mkstemp(suffix=".tsv")
        os.close(handle)
        self.addCleanup(os.unlink, path)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(header + rows)
        return path

    def test_real_gate_summary_has_eight_cases(self):
        rows = read_gate_summary(str(GATE_SUMMARY_PATH))
        self.assertEqual(8, len(rows))
        self.assertEqual({"Q01", "Q02", "Q03", "Q04", "Q05", "Q06", "Q07", "Q08"},
                         {row.case for row in rows})

    def test_positive_real_q01(self):
        result = check_applicability(str(GATE_SUMMARY_PATH), "Q01")
        self.assertEqual("N-B5-04", result.anchor)
        self.assertEqual(2, result.checked)

    def test_positive_temp_row_is_read(self):
        path = self._gate("Q01\t1\t0\n")
        self.assertEqual("N-B5-04", check_applicability(path, "Q01").anchor)

    def test_base_passed_rejected(self):
        path = self._gate("Q01\t0\t0\n")
        self.expect_code(
            "ANCHOR_APPLICABILITY_ONE_WAY", check_applicability, path, "Q01"
        )

    def test_ref_failed_rejected(self):
        path = self._gate("Q01\t1\t1\n")
        self.expect_code(
            "ANCHOR_APPLICABILITY_ONE_WAY", check_applicability, path, "Q01"
        )

    def test_missing_case_rejected(self):
        path = self._gate("Q99\t1\t0\n")
        self.expect_code("SCHEMA_VALUE_INVALID", check_applicability, path, "Q01")

    def test_malformed_rc_rejected(self):
        path = self._gate("Q01\tx\t0\n")
        self.expect_code("SCHEMA_VALUE_INVALID", check_applicability, path, "Q01")

    def test_duplicate_case_rejected(self):
        path = self._gate("Q01\t1\t0\nQ01\t1\t0\n")
        self.expect_code("SCHEMA_VALUE_INVALID", check_applicability, path, "Q01")

    def test_bad_header_rejected(self):
        path = self._gate("Q01\t1\t0\n", header="case\tbase\tref\n")
        self.expect_code("SCHEMA_VALUE_INVALID", read_gate_summary, path)


class TestAnchorComposite(HardRuleTestCase):
    """四锚一次过：顺序 N-B5-01 → 02 → 03/05 → 04。"""

    def setUp(self):
        self.catalog = anchor_catalog()
        self.scope = make_scope(questions=("Q01",))
        self.evidence = anchor_evidence(self.scope)
        self.facts = make_facts()
        self.pins = make_pins(self.facts)

    def _run(self, scope=None, evidence=None, pins=None, gate=None):
        return check_anchor(
            self.scope if scope is None else scope,
            self.evidence if evidence is None else evidence,
            self.catalog,
            str(HIDDEN_ROOT),
            str(GATE_SUMMARY_PATH) if gate is None else gate,
            self.pins if pins is None else pins,
            self.facts,
        )

    def test_positive_returns_four_results(self):
        results = self._run()
        self.assertEqual(4, len(results))
        self.assertEqual(
            ["N-B5-01", "N-B5-02", "N-B5-03", "N-B5-04"],
            [result.anchor for result in results],
        )

    def test_multi_question_checks_each_gate(self):
        scope = make_scope(questions=("Q01", "Q03", "Q07"))
        results = check_anchor(
            scope,
            anchor_evidence(scope),
            self.catalog,
            str(HIDDEN_ROOT),
            str(GATE_SUMMARY_PATH),
            self.pins,
            self.facts,
        )
        self.assertEqual(6, len(results))
        self.assertEqual(
            ["Q01", "Q03", "Q07"],
            [result.case for result in results if result.anchor == "N-B5-04"],
        )

    def test_version_drift_only(self):
        pins = VersionPins(
            self.facts.check_code_sha256, "3.11.15", self.facts.question_sha256
        )
        self.expect_code(
            "ANCHOR_VERSION_DRIFT", self._run, None, None, pins, None
        )

    def test_granularity_only(self):
        evidence = make_evidence(ids=(self.scope.assertion_ids[0],))
        self.expect_code(
            "ANCHOR_GRANULARITY_MISMATCH", self._run, None, evidence, None, None
        )

    def test_overflow_only(self):
        scope = ScopeRef(
            domain="m4a.code_fix",
            contract_id="RC-01",
            carrier_shape=("svc_retry.slot",),
            assertion_ids=("test_A1_D1_Q01",),
        )
        self.expect_code(
            "ANCHOR_DEPENDENCY_OVERFLOW",
            self._run,
            scope,
            anchor_evidence(scope),
            None,
            None,
        )

    def test_one_way_only(self):
        handle, path = tempfile.mkstemp(suffix=".tsv")
        os.close(handle)
        self.addCleanup(os.unlink, path)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("case\tbase_rc\tref_rc\nQ01\t0\t0\n")
        self.expect_code(
            "ANCHOR_APPLICABILITY_ONE_WAY", self._run, None, None, None, path
        )


class TestAnchorStructure(HardRuleTestCase):
    """结构性纪律：只依赖 schema、无硬编码断言、无布尔返回。"""

    def _source(self):
        return ANCHOR_SOURCE.read_text(encoding="utf-8")

    def _tree(self):
        return ast.parse(self._source())

    def test_no_isinstance(self):
        self.assertNotIn("isinstance(", self._source())

    def test_imports_do_not_cross_into_match_or_store(self):
        modules = []
        for node in ast.walk(self._tree()):
            if type(node) is ast.ImportFrom:
                modules.append(node.module or "")
            elif type(node) is ast.Import:
                modules.extend(alias.name for alias in node.names)
        self.assertIn("schema", modules)
        for module in modules:
            self.assertNotIn("match", module)
            self.assertNotIn("registry", module)
            self.assertNotIn("store", module)
            self.assertNotIn("ledger", module)

    def test_no_hardcoded_assertion_methods(self):
        pattern = re.compile(r"^test_A[1-3]_D[1-4]_Q0[1-8]$")
        hardcoded = [
            node.value
            for node in ast.walk(self._tree())
            if type(node) is ast.Constant
            and type(node.value) is str
            and pattern.match(node.value)
        ]
        self.assertEqual([], hardcoded)

    def test_no_boolean_returns(self):
        boolean_returns = [
            node
            for node in ast.walk(self._tree())
            if type(node) is ast.Return
            and type(node.value) is ast.Constant
            and type(node.value.value) is bool
        ]
        self.assertEqual([], boolean_returns)

    def test_success_returns_result_object_not_bool(self):
        scope = make_scope(questions=("Q01",))
        result = check_dependency_overflow(
            scope, anchor_catalog(), collect_hidden_methods(str(HIDDEN_ROOT), "Q01")
        )
        self.assertIs(type(result), AnchorCheckResult)
        self.assertIsNot(type(result), bool)


# ---------------------------------------------------------------------------
# T2-6：store_lock.py —— 文件锁 + fsync + append-only 哈希链
# 锁死依据：M4a 任务卡 §4 B4；覆盖矩阵 行 16 / 行 112–114
# ---------------------------------------------------------------------------

STORE_LOCK_SOURCE = PROJECT_ROOT / "a2a_vec" / "hard_rule" / "store_lock.py"
HARD_RULE_SOURCES = PROJECT_ROOT / "a2a_vec" / "hard_rule"


def _write_text_file(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def _write_json_file(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(obj))


def _read_json_file(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _wait_for_path(path, proc, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if os.path.exists(path):
            return True
        if not proc.is_alive():
            return os.path.exists(path)
        time.sleep(0.01)
    return os.path.exists(path)


def _child_hold_and_append(jsonl_path, lock_path, ready_path, release_path, result_path):
    try:
        store = LockedChainStore(jsonl_path, lock_path=lock_path)
        with store.writer_lock():
            _write_text_file(ready_path, "ready\n")
            deadline = time.time() + 10.0
            while not os.path.exists(release_path):
                if time.time() > deadline:
                    raise RuntimeError("release timeout")
                time.sleep(0.005)
            record = store.append_under_lock({"writer": "A"})
        _write_json_file(result_path, {"ok": True, "seq": record.seq})
    except BaseException as exc:
        _write_json_file(
            result_path,
            {"ok": False, "code": getattr(exc, "code", type(exc).__name__)},
        )


def _child_append(jsonl_path, lock_path, ready_path, result_path):
    try:
        deadline = time.time() + 10.0
        while not os.path.exists(ready_path):
            if time.time() > deadline:
                raise RuntimeError("ready timeout")
            time.sleep(0.005)
        store = LockedChainStore(jsonl_path, lock_path=lock_path)
        record = store.append({"writer": "B"})
        _write_json_file(result_path, {"ok": True, "seq": record.seq})
    except HardRuleError as exc:
        _write_json_file(result_path, {"ok": False, "code": exc.code})
    except BaseException as exc:
        _write_json_file(
            result_path, {"ok": False, "code": type(exc).__name__}
        )


def _child_append_once(jsonl_path, lock_path, result_path):
    try:
        store = LockedChainStore(jsonl_path, lock_path=lock_path)
        record = store.append({"writer": "A"})
        _write_json_file(result_path, {"ok": True, "seq": record.seq})
    except BaseException as exc:
        _write_json_file(
            result_path,
            {"ok": False, "code": getattr(exc, "code", type(exc).__name__)},
        )


def scan_thread_lock_source(source, filename="<b4-inline>"):
    """AST 扫描：禁用 threading 及其 RLock/Lock；字符串常量不算违规。"""
    tree = ast.parse(source, filename=filename)
    for node in ast.walk(tree):
        if type(node) is ast.Import:
            for alias in node.names:
                if alias.name == "threading" or alias.name.startswith("threading."):
                    raise HardRuleError(
                        "THREAD_LOCK_FORBIDDEN",
                        "%s: line %d imports %r" % (filename, node.lineno, alias.name),
                    )
        elif type(node) is ast.ImportFrom:
            module = node.module or ""
            if module == "threading" or module.startswith("threading."):
                raise HardRuleError(
                    "THREAD_LOCK_FORBIDDEN",
                    "%s: line %d imports from threading" % (filename, node.lineno),
                )
        elif type(node) is ast.Attribute:
            if node.attr in ("RLock", "Lock"):
                raise HardRuleError(
                    "THREAD_LOCK_FORBIDDEN",
                    "%s: line %d uses .%s" % (filename, node.lineno, node.attr),
                )
        elif type(node) is ast.Name:
            if node.id in ("RLock", "Lock"):
                raise HardRuleError(
                    "THREAD_LOCK_FORBIDDEN",
                    "%s: line %d uses %s" % (filename, node.lineno, node.id),
                )
    return True


class TestWriterLock(HardRuleTestCase):
    """文件锁：O_CREAT|O_EXCL 原子创建、fsync、异常释放。"""

    def _lock_path(self):
        handle, path = tempfile.mkstemp(suffix=".lock")
        os.close(handle)
        os.unlink(path)
        self.addCleanup(lambda: os.path.exists(path) and os.unlink(path))
        return path

    def test_acquire_creates_and_release_removes(self):
        path = self._lock_path()
        lock = WriterLock(path)
        self.assertFalse(lock.held)
        lock.acquire()
        self.assertTrue(lock.held)
        self.assertTrue(os.path.isfile(path))
        lock.release()
        self.assertFalse(lock.held)
        self.assertFalse(os.path.exists(path))

    def test_second_acquire_rejected(self):
        path = self._lock_path()
        first = WriterLock(path)
        first.acquire()
        try:
            self.expect_code("WRITER_LOCK_HELD", WriterLock(path).acquire)
        finally:
            first.release()

    def test_context_manager_releases_on_exception(self):
        path = self._lock_path()
        with self.assertRaises(RuntimeError):
            with WriterLock(path):
                raise RuntimeError("boom")
        self.assertFalse(os.path.exists(path))
        with WriterLock(path):
            self.assertTrue(os.path.isfile(path))
        self.assertFalse(os.path.exists(path))

    def test_release_is_idempotent(self):
        path = self._lock_path()
        lock = WriterLock(path)
        lock.acquire()
        lock.release()
        lock.release()
        self.assertFalse(lock.held)

    def test_lock_file_contains_pid(self):
        path = self._lock_path()
        with WriterLock(path):
            with open(path, "r", encoding="ascii") as fh:
                self.assertEqual(str(os.getpid()), fh.read().strip())

    def test_acquire_fsync_failure_cleans_lock(self):
        path = self._lock_path()
        lock = WriterLock(path)
        with mock.patch.object(store_lock_module, "_fsync", side_effect=OSError("boom")):
            self.expect_code("FSYNC_FAILED", lock.acquire)
        self.assertFalse(lock.held)
        self.assertFalse(os.path.exists(path))
        lock.acquire()
        lock.release()

    def test_lock_path_must_be_str(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", WriterLock, 123)


class TestLockedChainStore(HardRuleTestCase):
    """append-only JSONL：seq/prev/genesis 与链校验。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "chain.jsonl")
        self.store = LockedChainStore(self.path)

    def test_first_record_uses_genesis(self):
        record = self.store.append({"n": 1})
        self.assertEqual(1, record.seq)
        self.assertEqual(GENESIS_SHA256, record.prev_sha256)
        self.assertEqual(64, len(record.entry_sha256))

    def test_two_records_link(self):
        first = self.store.append({"n": 1})
        second = self.store.append({"n": 2})
        self.assertEqual(2, second.seq)
        self.assertEqual(first.entry_sha256, second.prev_sha256)
        records = self.store.verify()
        self.assertEqual(2, len(records))
        self.assertEqual([{"n": 1}, {"n": 2}], [r.payload for r in records])

    def test_jsonl_matches_records(self):
        self.store.append({"n": 1})
        self.store.append({"n": 2})
        with open(self.path, "r", encoding="utf-8") as fh:
            lines = [json.loads(line) for line in fh if line.strip()]
        self.assertEqual(2, len(lines))
        self.assertEqual(1, lines[0]["seq"])
        self.assertEqual(lines[1]["prev_sha256"], lines[0]["entry_sha256"])

    def test_verify_empty_store(self):
        self.assertEqual((), self.store.verify())
        self.assertEqual((), self.store.records())
        self.assertIsNone(self.store.last())

    def test_append_rejects_non_dict(self):
        self.expect_code("SCHEMA_TYPE_MISMATCH", self.store.append, ["n", 1])

    def test_append_rejects_unserializable(self):
        self.expect_code(
            "SCHEMA_TYPE_MISMATCH", self.store.append, {"bad": object()}
        )

    def test_last_returns_tail(self):
        self.store.append({"n": 1})
        tail = self.store.append({"n": 2})
        self.assertEqual(tail, self.store.last())

    def test_nested_append_same_lock_rejected(self):
        with self.store.writer_lock():
            self.expect_code("WRITER_LOCK_HELD", self.store.append, {"n": 1})
        self.assertEqual(1, self.store.append({"n": 1}).seq)

    def test_malformed_json_rejected(self):
        _write_text_file(self.path, "{not json}\n")
        self.expect_code("CHAIN_HASH_MISMATCH", self.store.verify)


class TestChainTamper(HardRuleTestCase):
    """N-B4-02：改 prev_sha / 记录体 / 摘要 / 乱序 / 缺行均拒。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "chain.jsonl")
        self.store = LockedChainStore(self.path)
        self.store.append({"n": 1})
        self.store.append({"n": 2})

    def _rows(self):
        with open(self.path, "r", encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]

    def _write_rows(self, rows):
        with open(self.path, "w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(canonical_json(row) + "\n")

    def test_tampered_prev_sha_rejected(self):
        rows = self._rows()
        rows[1]["prev_sha256"] = sha("f")
        self._write_rows(rows)
        self.expect_code("CHAIN_HASH_MISMATCH", self.store.verify)

    def test_tampered_payload_rejected(self):
        rows = self._rows()
        rows[0]["payload"]["n"] = 99
        self._write_rows(rows)
        self.expect_code("CHAIN_HASH_MISMATCH", self.store.verify)

    def test_tampered_entry_sha_rejected(self):
        rows = self._rows()
        rows[1]["entry_sha256"] = sha("e")
        self._write_rows(rows)
        self.expect_code("CHAIN_HASH_MISMATCH", self.store.verify)

    def test_reordered_records_rejected(self):
        rows = self._rows()
        self._write_rows([rows[1], rows[0]])
        self.expect_code("CHAIN_HASH_MISMATCH", self.store.verify)

    def test_missing_head_rejected(self):
        rows = self._rows()
        self._write_rows([rows[1]])
        self.expect_code("CHAIN_HASH_MISMATCH", self.store.verify)

    def test_append_after_tamper_rejected_and_lock_released(self):
        rows = self._rows()
        rows[0]["payload"]["n"] = 99
        self._write_rows(rows)
        self.expect_code("CHAIN_HASH_MISMATCH", self.store.append, {"n": 3})
        self.assertFalse(os.path.exists(self.store.lock_path))


class TestConcurrentWriters(HardRuleTestCase):
    """N-B4-01：真实双进程并写，第二个被拒；锁释放后可继续写。"""

    def _paths(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = tmp.name
        return (
            os.path.join(root, "chain.jsonl"),
            os.path.join(root, "chain.jsonl.lock"),
            os.path.join(root, "ready"),
            os.path.join(root, "release"),
            os.path.join(root, "a.json"),
            os.path.join(root, "b.json"),
        )

    def _terminate(self, proc):
        proc.join(20.0)
        if proc.is_alive():
            proc.terminate()
            proc.join(5.0)
        self.assertFalse(proc.is_alive())

    def test_two_real_processes_second_rejected(self):
        jsonl, lock_path, ready, release, result_a, result_b = self._paths()
        ctx = multiprocessing.get_context("spawn")
        holder = ctx.Process(
            target=_child_hold_and_append,
            args=(jsonl, lock_path, ready, release, result_a),
        )
        challenger = ctx.Process(
            target=_child_append,
            args=(jsonl, lock_path, ready, result_b),
        )
        holder.start()
        self.assertIs(type(holder.pid), int)
        self.assertGreater(holder.pid, 0)
        self.assertNotEqual(os.getpid(), holder.pid)
        try:
            self.assertTrue(
                _wait_for_path(ready, holder, 15.0),
                "holder process did not acquire lock",
            )
            challenger.start()
            self.assertIs(type(challenger.pid), int)
            self.assertGreater(challenger.pid, 0)
            self.assertNotEqual(os.getpid(), challenger.pid)
            self.assertTrue(
                _wait_for_path(result_b, challenger, 15.0),
                "challenger process did not finish",
            )
            b_result = _read_json_file(result_b)
            self.assertFalse(b_result["ok"])
            self.assertEqual("WRITER_LOCK_HELD", b_result["code"])

            _write_text_file(release, "go\n")
            self.assertTrue(
                _wait_for_path(result_a, holder, 15.0),
                "holder process did not finish",
            )
            a_result = _read_json_file(result_a)
            self.assertTrue(a_result["ok"])
            self.assertEqual(1, a_result["seq"])
        finally:
            self._terminate(holder)
            if challenger.pid is not None:
                self._terminate(challenger)

        self.assertFalse(os.path.exists(lock_path))
        store = LockedChainStore(jsonl, lock_path=lock_path)
        records = store.verify()
        self.assertEqual(1, len(records))
        self.assertEqual({"writer": "A"}, records[0].payload)

    def test_lock_released_after_process_allows_next_writer(self):
        jsonl, lock_path, _ready, _release, result_a, _result_b = self._paths()
        ctx = multiprocessing.get_context("spawn")
        writer = ctx.Process(
            target=_child_append_once, args=(jsonl, lock_path, result_a)
        )
        writer.start()
        self.assertIs(type(writer.pid), int)
        self.assertGreater(writer.pid, 0)
        self.assertNotEqual(os.getpid(), writer.pid)
        try:
            self.assertTrue(
                _wait_for_path(result_a, writer, 15.0),
                "child writer did not finish",
            )
            self.assertTrue(_read_json_file(result_a)["ok"])
        finally:
            self._terminate(writer)
        self.assertFalse(os.path.exists(lock_path))
        store = LockedChainStore(jsonl, lock_path=lock_path)
        self.assertEqual(2, store.append({"writer": "parent"}).seq)


class TestFsyncFailure(HardRuleTestCase):
    """FSYNC_FAILED：回滚未持久化记录并释放锁。"""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "chain.jsonl")
        self.store = LockedChainStore(self.path)
        self.store.append({"n": 1})

    def test_append_fsync_failure_rolls_back_and_releases(self):
        with self.store.writer_lock():
            with mock.patch.object(
                store_lock_module, "_fsync", side_effect=OSError("boom")
            ):
                self.expect_code(
                    "FSYNC_FAILED", self.store.append_under_lock, {"n": 2}
                )
        self.assertFalse(os.path.exists(self.store.lock_path))
        self.assertEqual(1, len(self.store.verify()))
        self.assertEqual(2, self.store.append({"n": 2}).seq)

    def test_failure_does_not_leave_partial_jsonl(self):
        with self.store.writer_lock():
            with mock.patch.object(
                store_lock_module, "_fsync", side_effect=OSError("boom")
            ):
                self.expect_code(
                    "FSYNC_FAILED", self.store.append_under_lock, {"n": 2}
                )
        with open(self.path, "r", encoding="utf-8") as fh:
            lines = [line for line in fh if line.strip()]
        self.assertEqual(1, len(lines))


class TestB4StaticScan(HardRuleTestCase):
    """N-B4-03：AST 扫描 threading/RLock，注入样本必须被抓。"""

    def test_all_hard_rule_sources_clean(self):
        sources = sorted(HARD_RULE_SOURCES.glob("*.py"))
        self.assertIn("store_lock.py", {p.name for p in sources})
        for path in sources:
            self.assertIs(
                True,
                scan_thread_lock_source(
                    path.read_text(encoding="utf-8"), str(path)
                ),
            )

    def test_injected_threading_rlock_rejected(self):
        samples = [
            "import threading\nlock = threading.RLock()\n",
            "import threading as t\nlock = t.Lock()\n",
            "from threading import RLock\n",
        ]
        for sample in samples:
            self.expect_code(
                "THREAD_LOCK_FORBIDDEN", scan_thread_lock_source, sample
            )

    def test_scanner_is_not_vacuous(self):
        self.assertIs(True, scan_thread_lock_source("x = 1\n"))
        self.expect_code(
            "THREAD_LOCK_FORBIDDEN",
            scan_thread_lock_source,
            "import threading\nlock = threading.RLock()\n",
        )

    def test_scanner_is_ast_not_grep(self):
        source = 'NOTE = "threading.RLock"\nNAME = "Lock"\n'
        self.assertIs(True, scan_thread_lock_source(source))

    def test_store_lock_source_has_no_thread_import(self):
        tree = ast.parse(STORE_LOCK_SOURCE.read_text(encoding="utf-8"))
        modules = []
        for node in ast.walk(tree):
            if type(node) is ast.ImportFrom:
                modules.append(node.module or "")
            elif type(node) is ast.Import:
                modules.extend(alias.name for alias in node.names)
        self.assertNotIn("threading", modules)


if __name__ == "__main__":
    unittest.main(verbosity=2)
