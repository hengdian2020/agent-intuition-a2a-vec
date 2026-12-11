# M4a 硬规则层（`a2a_vec/hard_rule/`）

M4a 硬规则层：以**精确键 + 可验证证据 + 有效期 + 冲突冻结**证明权威规则复用。
本目录是 M4a 专用**独立目录**，与换骨架 S1 线**物理隔离**：仅使用标准库 + 包内相对导入，
无跨线 import；与 S1 只通过 `ASSERTION_INDEX.tsv` / `GATE_SUMMARY.tsv` / `hidden/Qxx/test_contract.py`
等**只读文件路径**对接。模块级变更记录见同目录 `CHANGELOG.md`。

- 任务卡：`A2A-VEC/M4a_任务卡_20261204.md`（`8701af3f…`）
- 覆盖矩阵：`A2A-VEC/M4a_覆盖矩阵_20261204.md`（`30091ab7…`）
- 测试：`a2a_vec/tests/test_m4a.py`（269 条独立用例）

## 1. 六模块总览

| 文件 | 任务 | 入库提交 | 职责 |
|:--|:--|:--|:--|
| `__init__.py` | T2-2 | `7ce72e3` | 包入口；仅转出 `schema.py` 的公开类型。T2-3～T2-6 模块请按显式子模块导入 |
| `schema.py` | T2-2 | `7ce72e3` | `RuleStatus` / `ScopeRef` / `RuleKey` / `Evidence` / `HardRule` / `HardRuleError`；精确类型、时间退化、冲突冻结、`REVOKED` 终态、断言索引加载 |
| `registry.py` | T2-3 | `e92c240` | `RuleRegistry` 注册/查询/去重/状态迁移；冲突双向冻结；`AuthorityAdapterRegistry` 三值来源与 append-only 哈希链 |
| `match.py` | T2-4 | `ce115a4` | `RuleMatcher` / `match_snapshot`：`RuleKey` 严格相等 + `scope_schema` 双向强校验；零相似度路径 |
| `anchor_checks.py` | T2-5 | `891be18` | B5 四条假锚 fail-closed：依赖越界、版本漂移、粒度/差集、适用性单侧门；真读索引、隐藏测试 AST、`GATE_SUMMARY.tsv` |
| `store_lock.py` | T2-6 | `f652618` | `WriterLock`（`O_CREAT|O_EXCL` + fsync）与 `LockedChainStore`（append-only JSONL 哈希链） |

> `__init__.py` 保持 T2-2 入库字节，不随 T2-3～T2-6 追加导出；请显式 `from a2a_vec.hard_rule.registry import RuleRegistry` 等。
> `a2a_vec/ledger.py` 未接线：避免 S1 反向依赖，详见 T2-6 回执。

## 2. 用户入口：最小可运行示例

在**项目根目录**保存为 `demo.py` 后运行 `python3 demo.py`（3.9.6 / 3.11.15 均可）：

```python
import tempfile
from pathlib import Path

from a2a_vec.hard_rule.schema import Evidence, HardRule, RuleKey, ScopeRef
from a2a_vec.hard_rule.registry import RuleRegistry
from a2a_vec.hard_rule.match import RuleMatcher
from a2a_vec.hard_rule.anchor_checks import (
    VersionPins,
    check_anchor,
    load_assertion_catalog,
    read_version_facts,
)
from a2a_vec.hard_rule.store_lock import LockedChainStore

ROOT = Path.cwd()
R3 = ROOT / "RE_SKELETON_20261204" / "R3"

# 1) 构造 scope：断言编号只从 ASSERTION_INDEX.tsv 取（30 行）
catalog = load_assertion_catalog()
scope = ScopeRef(
    domain="m4a.code_fix",
    contract_id="RC-01",
    carrier_shape=("svc_retry.slot",),
    assertion_ids=catalog.methods_for("RC-01", ("Q01",)),
)

# 2) 构造 evidence：source_type 只允许 unittest_runner / sealed_receipt / human_signoff
evidence = Evidence(
    source_type="unittest_runner",
    source_sha256="a" * 64,
    artifact_path="A2A-VEC/M4a_evidence/SCHEMA_SELFTEST.stdout",
    assertion_ids=scope.assertion_ids,
    observed_at="2026-12-10T14:00:00+08:00",
    recorded_at="2026-12-10T14:00:00+08:00",
)

# 3) 构造 rule：scope_schema 是适用范围，不是任务实例输出
rule = HardRule(
    rule_key=RuleKey(
        domain="m4a.code_fix",
        claim="retry ceiling must be monotone",
        scope=scope,
    ),
    scope_schema={"window": "daily", "retry_ceiling_max": 3},
    evidence=evidence,
    valid_from="2026-12-10T14:00:00+08:00",
)

# 4) 注册 + 精确匹配（只读 registry.snapshot()）
registry = RuleRegistry()
registry.register(rule)
matched = RuleMatcher(registry).match(
    rule.rule_key, {"window": "daily", "retry_ceiling_max": 3}
)
assert matched is rule

# 5) 四假锚机检：真读 check_code.py / 题面 / 隐藏测试 / GATE_SUMMARY.tsv
facts = read_version_facts(
    str(R3 / "harness" / "check_code.py"),
    str(R3 / "questions" / "Q01" / "prompt.md"),
    "3.9.6",
)
pins = VersionPins(
    facts.check_code_sha256, facts.python_version, facts.question_sha256
)
results = check_anchor(
    scope,
    evidence,
    catalog,
    str(R3 / "hidden"),
    str(R3 / "evidence" / "GATE_SUMMARY.tsv"),
    pins,
    facts,
)

# 6) 单写者写链 + 全链复算
chain = LockedChainStore(str(Path(tempfile.mkdtemp()) / "chain.jsonl"))
record = chain.append({"event": "demo", "rule": rule.rule_key.claim})
assert len(chain.verify()) == 1

print("matched:", matched.rule_key.claim)
print("anchors:", [result.anchor for result in results])
print("chain seq:", record.seq)
```

预期输出：

```text
matched: retry ceiling must be monotone
anchors: ['N-B5-01', 'N-B5-02', 'N-B5-03', 'N-B5-04']
chain seq: 1
```

要点：

- `ScopeRef.assertion_ids` / `Evidence.assertion_ids` 必须是 `test_A*_D*_Q*` 且属于同一契约族；
  `Q07` 同时承载 A1/A3，两个契约族分别校验。
- `HardRule.scope_schema` 只放适用范围（标量/标量元组）；任务输出键（如 `line_count`）会被拒。
- `match` 的请求 `scope_schema` 必须与规则**键集合相等、逐项类型与值严格相等**；
  `True` 不等同于 `1`。
- `check_anchor` 按 B5 顺序执行；任一假锚失败抛 `HardRuleError`，不返回半有效对象。

## 3. 错误码清单（`HardRuleError.code`）

### `schema.py`（17）

```text
SCHEMA_ASSERTION_CONTRACT_MISMATCH   SCHEMA_ASSERTION_ID_DUPLICATE
SCHEMA_ASSERTION_ID_INVALID          SCHEMA_CONFLICT_DUPLICATE
SCHEMA_CONFLICT_SELF                 SCHEMA_CONFLICT_STATE
SCHEMA_INDEX_HEADER_INVALID          SCHEMA_INDEX_ROW_COUNT
SCHEMA_INDEX_ROW_INVALID             SCHEMA_INDEX_TRIPLE_DUPLICATE
SCHEMA_SCOPE_OUTPUT_LEAK             SCHEMA_SOURCE_TYPE_INVALID
SCHEMA_TERMINAL_STATE                SCHEMA_TIME_INVALID
SCHEMA_TIME_ORDER                    SCHEMA_TYPE_MISMATCH
SCHEMA_VALUE_INVALID
```

### `registry.py`（35）

```text
REGISTRY_ADAPTER_ARTIFACT_MISSING     REGISTRY_ADAPTER_DUPLICATE
REGISTRY_ADAPTER_ERRORS_PRESENT      REGISTRY_ADAPTER_FIELD_MISSING
REGISTRY_ADAPTER_HASH_INVALID        REGISTRY_ADAPTER_HASH_MISMATCH
REGISTRY_ADAPTER_ISOLATION_REQUIRED  REGISTRY_ADAPTER_ONE_WAY
REGISTRY_ADAPTER_PAYLOAD_INVALID     REGISTRY_ADAPTER_RC_NONZERO
REGISTRY_ADAPTER_SELF_ASSERTED       REGISTRY_ADAPTER_SIGNOFF_INVALID
REGISTRY_ADAPTER_SIGNOFF_MISSING     REGISTRY_ADAPTER_SOURCE_MISMATCH
REGISTRY_ADAPTER_SPEC_INVALID        REGISTRY_ADAPTER_UNREGISTERED
REGISTRY_ADAPTER_VALIDATOR_MISSING   REGISTRY_ADAPTER_VERSION_MISMATCH
REGISTRY_ASSERTION_EMPTY             REGISTRY_ASSERTION_NOT_IN_INDEX
REGISTRY_CHAIN_HASH_MISMATCH         REGISTRY_CONFLICT_UNFROZEN
REGISTRY_CONFLICT_UNMARKED           REGISTRY_CONTRACT_UNKNOWN
REGISTRY_DUPLICATE_KEY               REGISTRY_EVIDENCE_SCOPE_MISMATCH
REGISTRY_INDEX_FAMILY_MISMATCH       REGISTRY_QUESTION_UNKNOWN
REGISTRY_RULE_NOT_FOUND              REGISTRY_SCOPE_DOMAIN_MISMATCH
REGISTRY_SOURCE_TYPE_INVALID         SCHEMA_CONFLICT_SELF
SCHEMA_TERMINAL_STATE                SCHEMA_TYPE_MISMATCH
SCHEMA_VALUE_INVALID
```

### `match.py`（9）

```text
MATCH_KEY_NOT_FOUND                  MATCH_RULE_FROZEN
MATCH_RULE_NOT_ACTIVE                MATCH_RULE_REVOKED
MATCH_SNAPSHOT_DUPLICATE             SCHEMA_SCOPE_MISMATCH
SCHEMA_SCOPE_OUTPUT_LEAK             SCHEMA_TYPE_MISMATCH
SCHEMA_VALUE_INVALID
```

### `anchor_checks.py`（6）

```text
ANCHOR_APPLICABILITY_ONE_WAY         ANCHOR_DEPENDENCY_OVERFLOW
ANCHOR_GRANULARITY_MISMATCH          ANCHOR_VERSION_DRIFT
SCHEMA_TYPE_MISMATCH                 SCHEMA_VALUE_INVALID
```

### `store_lock.py`（5）

```text
CHAIN_HASH_MISMATCH                  FSYNC_FAILED
WRITER_LOCK_HELD                     SCHEMA_TYPE_MISMATCH
SCHEMA_VALUE_INVALID
```

`__init__.py` 不新增错误码，仅转出 `schema.py` 的公开类型。

## 4. 测试与口径

```bash
# M4a 独立用例：269 条
python3.9 -m unittest a2a_vec.tests.test_m4a -v
python3.11 -m unittest a2a_vec.tests.test_m4a -v

# 既有测试：84 条
python3.9 a2a_vec/tests/run_tests.py
python3.11 a2a_vec/tests/run_tests.py
```

- **269 条 M4a**：T2-2 57 + T2-3 66 + T2-4 55 + T2-5 60 + T2-6 31。
- **84 条既有**：`run_tests.py` 8 + `test_m1b` 23 + `test_m2` 16 + `test_m3` 33 + `test_m4_hg4` 4。
  71→78→84 口径见 `ERR-20261210-004`；锁死文档中的「71 条」表述不改。
- 双 runtime：Python **3.9.6** 与 **3.11.15** 均实跑全量，不以 `py_compile` 静态替代。
- SHA 基线纪律：`python3 gen_manifest_sha256.py --verify MANIFEST_SHA256_20261204.txt`
  必须 `100% 一致`；源码提交必须先于基线提交；严禁 `--amend` / 改写历史 / `git add -A`。

## 5. 红线

- **T3-7 继续锁定**：不得启任何 A/B/C 正式跑批；本目录不产生跑批结果。
- 生产台账 `245d48b9c4b68b93f60bcce7afbcc500f9315bf4aaf07902d0c68bb356b5a671` 严禁触碰。
- `eval/RUN.lock` `889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768` / mode `444` 严禁触碰。
- holdout、正式题库、`candidate`、`golden_v22`、v5 冻结件严禁触碰。
- 不 import S1 模块；不写 S1 文件；证据只经只读文件路径读取。
