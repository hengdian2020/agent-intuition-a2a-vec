"""M4a T2-2 测试：schema 五条硬约束正负例 + 断言编号来源纪律。

锁死基准：``M4a_任务卡_20261204.md`` §3 / ``M4a_覆盖矩阵_20261204.md`` §4.2–§4.3。
断言编号一律取自 ``ASSERTION_INDEX.tsv``（30 行），不在测试内硬编码清单。
"""

import os
import sys
import tempfile
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
