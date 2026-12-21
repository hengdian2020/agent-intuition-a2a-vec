"""M4a T2-5 锚点机检（锁死基准 v1.0）。

实现依据（唯一）：

  - ``A2A-VEC/M4a_任务卡_20261204.md`` §4 B5（sha256 ``8701af3f…``）
  - ``A2A-VEC/M4a_覆盖矩阵_20261204.md`` 行 17 / §4.2 / 行 62–75 / 行 115–119
    （sha256 ``30091ab7…``）

四条假锚全部 fail-closed，错误码固定不得改名：

====================== ============================================== ==============================
假锚                    机检                                            拒绝码
====================== ============================================== ==============================
N-B5-01 依赖集越界      隐藏测试实际断言集 - scope 断言集 非空          ``ANCHOR_DEPENDENCY_OVERFLOW``
N-B5-02 版本漂移        check_code.py sha / Python 版本 / 题面 sha      ``ANCHOR_VERSION_DRIFT``
                       三件逐一比对，任一不等
N-B5-03 粒度洗白        Evidence 与 Scope 集合相等（1:1），且覆盖该题    ``ANCHOR_GRANULARITY_MISMATCH``
N-B5-05 断言差集        全维度；对称差非空即拒
N-B5-04 适用性自证      真读 GATE_SUMMARY.tsv：base 未通过 ∧ ref 通过  ``ANCHOR_APPLICABILITY_ONE_WAY``
====================== ============================================== ==============================

断言编号唯一来源＝``ASSERTION_INDEX.tsv``（30 行；RC-01 9 / RC-02 12 / RC-03 9）。
三元组 ``(contract, assertion, question)`` 唯一；``A1/D1`` 跨 Q01/Q03/Q07 三次是
同一契约维度跨题实例化，不是重复编号，不得按 ``(contract, assertion)`` 二元组
去重成 10 条。``CONTRACT_COVERAGE_V3.csv`` 不提供断言编号。

所有检查成功返回不可变 ``AnchorCheckResult``，失败统一抛 ``HardRuleError(code)``；
不返回 ``True``/``False`` 布尔，不返回半有效对象。
"""

from __future__ import annotations

import ast
import hashlib
import os
import platform
import re
from dataclasses import dataclass
from types import MappingProxyType
from typing import Dict, FrozenSet, Mapping, Optional, Tuple

from .schema import (
    AssertionIndexRow,
    Evidence,
    HardRuleError,
    ScopeRef,
    check_type,
    load_assertion_index,
)

__all__ = [
    "AnchorCheckResult",
    "AssertionCatalog",
    "DEFAULT_ASSERTION_INDEX_PATH",
    "DEFAULT_GATE_SUMMARY_PATH",
    "DEFAULT_HIDDEN_ROOT",
    "GateRow",
    "VersionFacts",
    "VersionPins",
    "check_anchor",
    "check_applicability",
    "check_dependency_overflow",
    "check_granularity",
    "check_version_drift",
    "collect_hidden_methods",
    "collect_hidden_methods_for_questions",
    "file_sha256",
    "load_assertion_catalog",
    "read_gate_summary",
    "read_version_facts",
]


# ---------------------------------------------------------------------------
# 路径与常量
# ---------------------------------------------------------------------------
def _project_root() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(os.path.dirname(here))


_R3_ROOT = os.path.join(_project_root(), "RE_SKELETON_20261204", "R3")
DEFAULT_ASSERTION_INDEX_PATH = os.path.join(_R3_ROOT, "evidence", "ASSERTION_INDEX.tsv")
DEFAULT_GATE_SUMMARY_PATH = os.path.join(_R3_ROOT, "evidence", "GATE_SUMMARY.tsv")
DEFAULT_HIDDEN_ROOT = os.path.join(_R3_ROOT, "hidden")
# The wheel ships both lookup tables. Hidden test suites remain external.
_bundled_index = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ASSERTION_INDEX.tsv")
if os.path.isfile(_bundled_index):
    DEFAULT_ASSERTION_INDEX_PATH = _bundled_index
    DEFAULT_GATE_SUMMARY_PATH = os.path.join(
        os.path.dirname(os.path.dirname(_bundled_index)), "example", "GATE_SUMMARY.tsv"
    )

# R1 断言族 ↔ 契约映射（任务卡 §4.1.1 / 覆盖矩阵 §4.1）
_CONTRACT_TO_FAMILY: Dict[str, str] = {"RC-01": "A1", "RC-02": "A2", "RC-03": "A3"}
_EXPECTED_FAMILY_COUNTS = {"A1": 9, "A2": 12, "A3": 9}
_EXPECTED_CATALOG_ROWS = 30

_ASSERTION_METHOD_RE = re.compile(r"^test_A([1-3])_D([1-4])_Q(0[1-8])$")
_QUESTION_RE = re.compile(r"^Q0[1-8]$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_RC_TEXT_RE = re.compile(r"^-?[0-9]+$")

_ANCHOR_IDS = frozenset({"N-B5-01", "N-B5-02", "N-B5-03", "N-B5-04"})


def _require_text(field_name: str, value: str) -> None:
    check_type(field_name, value, "str")
    if not value or value != value.strip():
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "%s must be a non-empty trimmed str" % field_name
        )


def _require_sha256(field_name: str, value: str) -> None:
    _require_text(field_name, value)
    if _SHA256_RE.match(value) is None:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "%s must be 64 lowercase hex chars" % field_name
        )


def _read_text(path: str, field_name: str = "path") -> str:
    _require_text(field_name, path)
    if not os.path.isfile(path):
        raise HardRuleError("SCHEMA_VALUE_INVALID", "%s not found: %s" % (field_name, path))
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()
    except OSError as exc:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "%s unreadable: %s (%s)" % (field_name, path, exc)
        ) from None


def file_sha256(path: str) -> str:
    """读取文件字节并返回 sha256；不存在/不可读一律 fail-closed。"""
    _require_text("path", path)
    if not os.path.isfile(path):
        raise HardRuleError("SCHEMA_VALUE_INVALID", "file not found: %s" % path)
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as exc:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "file unreadable: %s (%s)" % (path, exc)
        ) from None
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# 断言索引目录（真读 ASSERTION_INDEX.tsv，不硬编码 30 条）
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AssertionCatalog:
    rows: Tuple[AssertionIndexRow, ...]
    path: str = ""

    def __post_init__(self) -> None:
        check_type("AssertionCatalog.rows", self.rows, "tuple")
        if self.path:
            _require_text("AssertionCatalog.path", self.path)
        if len(self.rows) != _EXPECTED_CATALOG_ROWS:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID",
                "ASSERTION_INDEX 必须有 %d 行，实得 %d"
                % (_EXPECTED_CATALOG_ROWS, len(self.rows)),
            )
        methods = []
        triples = []
        counts: Dict[str, int] = {}
        for index, row in enumerate(self.rows):
            if type(row) is not AssertionIndexRow:
                raise HardRuleError(
                    "SCHEMA_TYPE_MISMATCH",
                    "rows[%d] must be AssertionIndexRow, got %s"
                    % (index, type(row).__name__),
                )
            for field_name in ("question", "contract", "assertion", "method"):
                _require_text(
                    "AssertionIndexRow.%s" % field_name, getattr(row, field_name)
                )
            expected_method = "test_%s_%s_%s" % (
                row.contract,
                row.assertion,
                row.question,
            )
            if row.method != expected_method:
                raise HardRuleError(
                    "SCHEMA_VALUE_INVALID",
                    "rows[%d].method %r != %r" % (index, row.method, expected_method),
                )
            if _ASSERTION_METHOD_RE.match(row.method) is None:
                raise HardRuleError(
                    "SCHEMA_VALUE_INVALID",
                    "rows[%d].method %r is not test_A*_D*_Q*" % (index, row.method),
                )
            methods.append(row.method)
            triples.append((row.contract, row.assertion, row.question))
            counts[row.contract] = counts.get(row.contract, 0) + 1

        if len(set(methods)) != _EXPECTED_CATALOG_ROWS:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "断言 method 必须 30 条唯一"
            )
        if len(set(triples)) != _EXPECTED_CATALOG_ROWS:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID",
                "(contract, assertion, question) 三元组必须 30 条唯一",
            )
        if counts != _EXPECTED_FAMILY_COUNTS:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID",
                "断言族计数必须为 RC-01:9 / RC-02:12 / RC-03:9，实得 %s"
                % counts,
            )

    @property
    def methods(self) -> Tuple[str, ...]:
        return tuple(row.method for row in self.rows)

    @property
    def method_set(self) -> FrozenSet[str]:
        return frozenset(row.method for row in self.rows)

    @property
    def triples(self) -> Tuple[Tuple[str, str, str], ...]:
        return tuple((row.contract, row.assertion, row.question) for row in self.rows)

    @property
    def pairs(self) -> Tuple[Tuple[str, str], ...]:
        return tuple(sorted({(row.contract, row.assertion) for row in self.rows}))

    @property
    def counts(self) -> Dict[str, int]:
        result: Dict[str, int] = {}
        for row in self.rows:
            result[row.contract] = result.get(row.contract, 0) + 1
        return result

    @property
    def questions(self) -> Tuple[str, ...]:
        return tuple(sorted({row.question for row in self.rows}))

    def family_of(self, contract_id: str) -> str:
        _require_text("contract_id", contract_id)
        family = _CONTRACT_TO_FAMILY.get(contract_id)
        if family is None:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "契约 %r 不在 R1 映射内" % contract_id
            )
        return family

    def family_of_method(self, method: str) -> str:
        _require_text("method", method)
        if method not in self.method_set:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "%r 不在 ASSERTION_INDEX.tsv" % method
            )
        return method.split("_")[1]

    def question_of(self, method: str) -> str:
        _require_text("method", method)
        if method not in self.method_set:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "%r 不在 ASSERTION_INDEX.tsv" % method
            )
        return method.rsplit("_", 1)[1]

    def methods_for(
        self, contract_id: str, questions: Optional[Tuple[str, ...]] = None
    ) -> Tuple[str, ...]:
        family = self.family_of(contract_id)
        selected = None
        if questions is not None:
            check_type("questions", questions, "tuple")
            if not questions:
                raise HardRuleError("SCHEMA_VALUE_INVALID", "questions 不得为空元组")
            for question in questions:
                _require_text("questions[]", question)
                if _QUESTION_RE.match(question) is None:
                    raise HardRuleError(
                        "SCHEMA_VALUE_INVALID", "题号 %r 不合法" % question
                    )
            selected = set(questions)
        out = tuple(
            row.method
            for row in self.rows
            if row.contract == family
            and (selected is None or row.question in selected)
        )
        if not out:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID",
                "%s 在 %s 下没有断言实例" % (contract_id, questions),
            )
        return out


def load_assertion_catalog(path: Optional[str] = None) -> AssertionCatalog:
    """真读 TSV 构建目录；行数/表头/三元组由 schema 加载器强制校验。"""
    if path is None:
        path = DEFAULT_ASSERTION_INDEX_PATH
    _require_text("assertion_index_path", path)
    if not os.path.isfile(path):
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "ASSERTION_INDEX.tsv not found: %s" % path
        )
    rows = load_assertion_index(path)
    return AssertionCatalog(rows=rows, path=path)


# ---------------------------------------------------------------------------
# 隐藏测试实际断言集（AST，真读 test_contract.py）
# ---------------------------------------------------------------------------
def collect_hidden_methods(hidden_root: str, question: str) -> Tuple[str, ...]:
    _require_text("hidden_root", hidden_root)
    _require_text("question", question)
    if _QUESTION_RE.match(question) is None:
        raise HardRuleError("SCHEMA_VALUE_INVALID", "题号 %r 不合法" % question)
    path = os.path.join(hidden_root, question, "test_contract.py")
    source = _read_text(path, "hidden_test")
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as exc:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "hidden test 无法解析: %s (%s)" % (path, exc)
        ) from None
    names = set()
    for node in ast.walk(tree):
        if type(node) is ast.FunctionDef and _ASSERTION_METHOD_RE.match(node.name):
            if not node.name.endswith("_" + question):
                raise HardRuleError(
                    "SCHEMA_VALUE_INVALID",
                    "%s 中 %r 的题号与目录 %s 不一致"
                    % (path, node.name, question),
                )
            names.add(node.name)
    if not names:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "%s 未发现任何 test_A*_D*_Q* 方法" % path
        )
    return tuple(sorted(names))


def collect_hidden_methods_for_questions(
    hidden_root: str, questions: Tuple[str, ...]
) -> Tuple[str, ...]:
    check_type("questions", questions, "tuple")
    if not questions:
        raise HardRuleError("SCHEMA_VALUE_INVALID", "questions 不得为空元组")
    names = set()
    for question in questions:
        names.update(collect_hidden_methods(hidden_root, question))
    return tuple(sorted(names))


# ---------------------------------------------------------------------------
# GATE_SUMMARY.tsv（真读双向门）
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GateRow:
    case: str
    base_rc: int
    ref_rc: int

    def __post_init__(self) -> None:
        _require_text("GateRow.case", self.case)
        check_type("GateRow.base_rc", self.base_rc, "int")
        check_type("GateRow.ref_rc", self.ref_rc, "int")


def _parse_rc(case: str, field_name: str, raw: str) -> int:
    check_type("%s.%s" % (case, field_name), raw, "str")
    text = raw.strip()
    if not text or _RC_TEXT_RE.match(text) is None:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID",
            "%s.%s 不是整数: %r" % (case, field_name, raw),
        )
    return int(text)


def read_gate_summary(path: Optional[str] = None) -> Tuple[GateRow, ...]:
    """真读 GATE_SUMMARY.tsv，返回逐 case 的 base_rc/ref_rc。"""
    if path is None:
        path = DEFAULT_GATE_SUMMARY_PATH
    source = _read_text(path, "gate_summary_path")
    lines = source.splitlines()
    if not lines:
        raise HardRuleError("SCHEMA_VALUE_INVALID", "GATE_SUMMARY.tsv 为空")
    header = lines[0].split("\t")
    try:
        case_index = header.index("case")
        base_index = header.index("base_rc")
        ref_index = header.index("ref_rc")
    except ValueError:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID",
            "GATE_SUMMARY.tsv 表头必须含 case/base_rc/ref_rc，实得 %s" % header,
        ) from None

    rows = []
    seen = set()
    for line_number, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        cells = line.split("\t")
        if len(cells) <= max(case_index, base_index, ref_index):
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID",
                "GATE_SUMMARY.tsv 第 %d 行列数不足" % line_number,
            )
        case = cells[case_index]
        _require_text("GATE_SUMMARY.case", case)
        if case in seen:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "GATE_SUMMARY.tsv case %r 重复" % case
            )
        seen.add(case)
        rows.append(
            GateRow(
                case=case,
                base_rc=_parse_rc(case, "base_rc", cells[base_index]),
                ref_rc=_parse_rc(case, "ref_rc", cells[ref_index]),
            )
        )
    if not rows:
        raise HardRuleError("SCHEMA_VALUE_INVALID", "GATE_SUMMARY.tsv 无数据行")
    return tuple(rows)


# ---------------------------------------------------------------------------
# 版本三件套
# ---------------------------------------------------------------------------
def _validate_version_fields(
    check_code_sha256: str, python_version: str, question_sha256: str
) -> None:
    _require_sha256("check_code_sha256", check_code_sha256)
    _require_text("python_version", python_version)
    if python_version != python_version.strip():
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "python_version 不得含首尾空白"
        )
    _require_sha256("question_sha256", question_sha256)


@dataclass(frozen=True)
class VersionPins:
    check_code_sha256: str
    python_version: str
    question_sha256: str

    def __post_init__(self) -> None:
        _validate_version_fields(
            self.check_code_sha256, self.python_version, self.question_sha256
        )

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, str]) -> "VersionPins":
        if type(mapping) is not dict and type(mapping) is not MappingProxyType:
            raise HardRuleError(
                "SCHEMA_TYPE_MISMATCH",
                "pins mapping must be dict/MappingProxyType, got %s"
                % type(mapping).__name__,
            )
        required = ("check_code_sha256", "python_version", "question_sha256")
        for key in required:
            if key not in mapping:
                raise HardRuleError(
                    "SCHEMA_VALUE_INVALID", "pins 缺字段 %r" % key
                )
        return cls(
            check_code_sha256=mapping["check_code_sha256"],
            python_version=mapping["python_version"],
            question_sha256=mapping["question_sha256"],
        )


@dataclass(frozen=True)
class VersionFacts:
    check_code_sha256: str
    python_version: str
    question_sha256: str

    def __post_init__(self) -> None:
        _validate_version_fields(
            self.check_code_sha256, self.python_version, self.question_sha256
        )


def read_version_facts(
    check_code_path: str,
    question_path: str,
    python_version: Optional[str] = None,
) -> VersionFacts:
    """实算 check_code.py sha、题面 sha，并记录当前/指定 Python 版本。"""
    _require_text("check_code_path", check_code_path)
    _require_text("question_path", question_path)
    if python_version is None:
        python_version = platform.python_version()
    _require_text("python_version", python_version)
    return VersionFacts(
        check_code_sha256=file_sha256(check_code_path),
        python_version=python_version,
        question_sha256=file_sha256(question_path),
    )


# ---------------------------------------------------------------------------
# 检查结果（非布尔、不可变）
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AnchorCheckResult:
    anchor: str
    case: str
    checked: int
    detail: str = ""

    def __post_init__(self) -> None:
        _require_text("AnchorCheckResult.anchor", self.anchor)
        if self.anchor not in _ANCHOR_IDS:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "未知锚点编号 %r" % self.anchor
            )
        check_type("AnchorCheckResult.case", self.case, "str")
        check_type("AnchorCheckResult.checked", self.checked, "int")
        if self.checked < 0:
            raise HardRuleError("SCHEMA_VALUE_INVALID", "checked 不得为负")
        check_type("AnchorCheckResult.detail", self.detail, "str")


# ---------------------------------------------------------------------------
# 四条假锚
# ---------------------------------------------------------------------------
def _validate_scope_assertions(scope: ScopeRef, catalog: AssertionCatalog) -> None:
    family = catalog.family_of(scope.contract_id)
    for method in scope.assertion_ids:
        if method not in catalog.method_set:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID", "scope 断言 %r 不在索引" % method
            )
        if catalog.family_of_method(method) != family:
            raise HardRuleError(
                "SCHEMA_VALUE_INVALID",
                "scope 断言 %r 与契约 %s 不同族" % (method, scope.contract_id),
            )


def check_dependency_overflow(
    scope: ScopeRef,
    catalog: AssertionCatalog,
    actual_methods: Tuple[str, ...],
) -> AnchorCheckResult:
    """N-B5-01：隐藏测试实际断言集超出 scope 即拒。"""
    if type(scope) is not ScopeRef:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "scope must be exactly ScopeRef, got %s" % type(scope).__name__,
        )
    if type(catalog) is not AssertionCatalog:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "catalog must be exactly AssertionCatalog, got %s"
            % type(catalog).__name__,
        )
    check_type("actual_methods", actual_methods, "tuple")
    if not actual_methods:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "隐藏测试实际断言集不得为空"
        )
    _validate_scope_assertions(scope, catalog)

    family = catalog.family_of(scope.contract_id)
    actual = set()
    for method in actual_methods:
        _require_text("actual_methods[]", method)
        if method not in catalog.method_set:
            raise HardRuleError(
                "ANCHOR_DEPENDENCY_OVERFLOW",
                "实际断言 %r 不在 ASSERTION_INDEX.tsv，无法归一化" % method,
            )
        # 按索引归一化：只把与 scope 同契约族的实际断言计为依赖；
        # Q07 同时承载 A1/A3，另一族属于另一契约，不是本 scope 的依赖。
        if catalog.family_of_method(method) == family:
            actual.add(method)

    if not actual:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID",
            "scope 契约族 %s 在隐藏测试中没有实际断言" % family,
        )

    overflow = actual - set(scope.assertion_ids)
    if overflow:
        raise HardRuleError(
            "ANCHOR_DEPENDENCY_OVERFLOW",
            "隐藏测试依赖 %s 超出 scope 断言集 %s"
            % (sorted(overflow), sorted(scope.assertion_ids)),
        )
    return AnchorCheckResult(
        anchor="N-B5-01",
        case=scope.contract_id,
        checked=len(actual),
        detail="actual ⊆ scope",
    )


def check_version_drift(pins: VersionPins, facts: VersionFacts) -> AnchorCheckResult:
    """N-B5-02：check_code sha / Python 版本 / 题面 sha 三件逐一比对。"""
    if type(pins) is not VersionPins:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "pins must be exactly VersionPins, got %s" % type(pins).__name__,
        )
    if type(facts) is not VersionFacts:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "facts must be exactly VersionFacts, got %s" % type(facts).__name__,
        )
    fields = ("check_code_sha256", "python_version", "question_sha256")
    drift = [
        name for name in fields if getattr(pins, name) != getattr(facts, name)
    ]
    if drift:
        raise HardRuleError(
            "ANCHOR_VERSION_DRIFT",
            "版本漂移字段 %s（不得以断言条数代替）" % drift,
        )
    return AnchorCheckResult(
        anchor="N-B5-02",
        case="all",
        checked=len(fields),
        detail="check_code_sha256/python_version/question_sha256 全等",
    )


def check_granularity(
    scope: ScopeRef, evidence: Evidence, catalog: AssertionCatalog
) -> AnchorCheckResult:
    """N-B5-03 / N-B5-05：scope 与 evidence 必须集合相等且覆盖该题全维度。"""
    if type(scope) is not ScopeRef:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "scope must be exactly ScopeRef, got %s" % type(scope).__name__,
        )
    if type(evidence) is not Evidence:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "evidence must be exactly Evidence, got %s" % type(evidence).__name__,
        )
    if type(catalog) is not AssertionCatalog:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "catalog must be exactly AssertionCatalog, got %s"
            % type(catalog).__name__,
        )
    _validate_scope_assertions(scope, catalog)

    family = catalog.family_of(scope.contract_id)
    for method in evidence.assertion_ids:
        if method not in catalog.method_set:
            raise HardRuleError(
                "ANCHOR_GRANULARITY_MISMATCH",
                "Evidence 断言 %r 不在索引，疑似用外部文本冒充断言 ID" % method,
            )
        if catalog.family_of_method(method) != family:
            raise HardRuleError(
                "ANCHOR_GRANULARITY_MISMATCH",
                "Evidence 断言 %r 与契约 %s 不同族" % (method, scope.contract_id),
            )

    questions = tuple(
        sorted({catalog.question_of(method) for method in scope.assertion_ids})
    )
    expected = catalog.methods_for(scope.contract_id, questions)

    scope_missing = set(expected) - set(scope.assertion_ids)
    scope_extra = set(scope.assertion_ids) - set(expected)
    if scope_missing or scope_extra:
        raise HardRuleError(
            "ANCHOR_GRANULARITY_MISMATCH",
            "scope 未覆盖 %s 全维度：缺 %s，多 %s"
            % (list(questions), sorted(scope_missing), sorted(scope_extra)),
        )

    symmetric = set(scope.assertion_ids) ^ set(evidence.assertion_ids)
    if symmetric:
        raise HardRuleError(
            "ANCHOR_GRANULARITY_MISMATCH",
            "scope Δ evidence 非空：%s（必须集合相等 1:1）" % sorted(symmetric),
        )
    return AnchorCheckResult(
        anchor="N-B5-03",
        case=scope.contract_id,
        checked=len(expected),
        detail="scope == evidence，覆盖 %s 全维度（同时满足 N-B5-05）" % list(questions),
    )


def check_applicability(
    gate_summary_path: Optional[str], case: str
) -> AnchorCheckResult:
    """N-B5-04：真读 GATE_SUMMARY.tsv，base 未通过 ∧ ref 通过。"""
    _require_text("case", case)
    rows = read_gate_summary(gate_summary_path)
    selected = None
    for row in rows:
        if row.case == case:
            selected = row
            break
    if selected is None:
        raise HardRuleError(
            "SCHEMA_VALUE_INVALID", "GATE_SUMMARY.tsv 无 case %r" % case
        )
    if selected.base_rc == 0 or selected.ref_rc != 0:
        raise HardRuleError(
            "ANCHOR_APPLICABILITY_ONE_WAY",
            "双向门不成立：base_rc=%d ref_rc=%d（需 base≠0 ∧ ref=0）"
            % (selected.base_rc, selected.ref_rc),
        )
    return AnchorCheckResult(
        anchor="N-B5-04",
        case=case,
        checked=2,
        detail="base_rc=%d ref_rc=%d" % (selected.base_rc, selected.ref_rc),
    )


# ---------------------------------------------------------------------------
# 四锚一次过
# ---------------------------------------------------------------------------
def check_anchor(
    scope: ScopeRef,
    evidence: Evidence,
    catalog: AssertionCatalog,
    hidden_root: str,
    gate_summary_path: str,
    pins: VersionPins,
    facts: VersionFacts,
) -> Tuple[AnchorCheckResult, ...]:
    """按 B5 顺序执行四条假锚；任一失败即抛对应错误码。"""
    if type(scope) is not ScopeRef:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "scope must be exactly ScopeRef, got %s" % type(scope).__name__,
        )
    if type(catalog) is not AssertionCatalog:
        raise HardRuleError(
            "SCHEMA_TYPE_MISMATCH",
            "catalog must be exactly AssertionCatalog, got %s"
            % type(catalog).__name__,
        )
    _validate_scope_assertions(scope, catalog)
    questions = tuple(
        sorted({catalog.question_of(method) for method in scope.assertion_ids})
    )
    actual_methods = collect_hidden_methods_for_questions(hidden_root, questions)

    results = [
        check_dependency_overflow(scope, catalog, actual_methods),
        check_version_drift(pins, facts),
        check_granularity(scope, evidence, catalog),
    ]
    for question in questions:
        results.append(check_applicability(gate_summary_path, question))
    return tuple(results)
