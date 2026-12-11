# M4a 硬规则层 CHANGELOG

- 目录：`a2a_vec/hard_rule/`
- 性质：M4a 硬规则层**独立目录**，专用于硬规则数据结构、注册、匹配、锚点机检与单写者存储；
  不属于换骨架 S1 线，也不承载 C 臂经验库或正式跑批。
- 依据：`A2A-VEC/M4a_任务卡_20261204.md`（`8701af3f…`）与
  `A2A-VEC/M4a_覆盖矩阵_20261204.md`（`30091ab7…`）。
- 维护方式：**append-only**；已发布条目只追加、不覆写。`__init__.py` 保持 T2-2 入库字节，
  后续模块由测试/调用方以显式子模块路径导入。

## 1. 版本总览

| 版本 | 任务 | 模块 | 入库提交 | 独立用例 |
|:--|:--|:--|:--|--:|
| v1.0 | T2-2 | `schema.py` | `7ce72e3` | 57 |
| v1.0 | T2-3 | `registry.py` | `e92c240` | 66 |
| v1.0 | T2-4 | `match.py` | `ce115a4` | 55 |
| v1.0 | T2-5 | `anchor_checks.py` | `891be18` | 60 |
| v1.0 | T2-6 | `store_lock.py` | `f652618` | 31 |

M4a 独立用例合计：`57 + 66 + 55 + 60 + 31 = 269`（`a2a_vec/tests/test_m4a.py`）。

## 2. T2-2 `schema.py`

- 职责：硬规则层唯一数据结构与失败语义。
- 内容：`RuleStatus`（`ACTIVE` / `FROZEN` / `REVOKED`）、`ScopeRef`、`RuleKey`、`Evidence`、
  `HardRule`、`AssertionIndexRow`、`HardRuleError(code)`。
- 硬约束：`type(v) is` 精确类型（`bool`/`int` 双向拒）；`scope_schema` 是适用范围而非任务输出；
  `observed_at`/`recorded_at` 缺省退化为 `valid_from`；`conflict_with` 非空只能 `FROZEN`；
  `REVOKED` 为终态；失败统一抛 `HardRuleError(code)`，不返回半有效对象。
- 断言来源：`ASSERTION_INDEX.tsv`（30 行）；三元组 `(contract, assertion, question)` 唯一；
  `A1/D1` 跨 Q01/Q03/Q07 三次非重复，不按二元组去重成 10 条。
- 版本：v1.0；提交 `7ce72e3`；57 条独立用例。

## 3. T2-3 `registry.py`

- 职责：规则注册 / 查询 / 去重 / 状态迁移；权威适配器注册与 fail-closed 校验。
- 内容：`RuleRegistry`（精确键唯一、重复注册拒绝、冲突双向冻结、`REVOKED` 终态、
  `snapshot()` / `candidates()` 只读接口）；`AuthorityAdapterRegistry`（三值 `source_type`、
  五类首批适配器、append-only 哈希链）；断言编号纪律沿用 `schema.load_assertion_index`（30 行）。
- 硬约束：同 `scope` 不同 `claim` 必须双向冻结；证据断言必须落在规则适用范围；
  未注册适配器 / 版本漂移 / 哈希不符 / 单向门 / 缺人签 / AI 自证一律拒绝。
- 版本：v1.0；提交 `e92c240`；66 条独立用例。

## 4. T2-4 `match.py`

- 职责：硬规则精确键匹配。
- 内容：`RuleMatcher`、`match_snapshot()`；只做 `RuleKey` 严格相等 + `scope_schema` 双向强校验
  （键集合相等、逐项类型与值严格相等）。
- 四态：命中（`ACTIVE`）返回原规则；键缺失 `MATCH_KEY_NOT_FOUND`；scope 越界
  `SCHEMA_SCOPE_MISMATCH`；冻结 `MATCH_RULE_FROZEN`；撤销 `MATCH_RULE_REVOKED`。
- 边界：零相似度路径；不 import `simhash`、不调用 `hamming_distance`；
  规则集只经 `registry.snapshot()`，不直接读 `store.py` / `ledger.py`。
- 版本：v1.0；提交 `ce115a4`；55 条独立用例。

## 5. T2-5 `anchor_checks.py`

- 职责：B5 四条假锚 fail-closed 机检。
- 内容：`AssertionCatalog`、隐藏测试 AST 采集、`GATE_SUMMARY.tsv` 真读、版本三件套
  （`check_code.py` sha / Python 版本 / 题面 sha）、`check_anchor()` 组合检查。
- 错误码（不得改名）：`ANCHOR_DEPENDENCY_OVERFLOW`、`ANCHOR_VERSION_DRIFT`、
  `ANCHOR_GRANULARITY_MISMATCH`、`ANCHOR_APPLICABILITY_ONE_WAY`。
- 硬约束：依赖集按契约族归一化后 `actual - scope` 非空即拒；版本漂移不得以断言条数代替；
  `scope` 与 `Evidence` 必须集合相等 1:1 且覆盖该题全维度；适用性必须 `base≠0 ∧ ref=0`。
- 版本：v1.0；提交 `891be18`；60 条独立用例。

## 6. T2-6 `store_lock.py`

- 职责：单写者存储原语。
- 内容：`WriterLock`（`os.open(O_CREAT|O_EXCL)` 原子创建 + pid + `fsync` + `try/finally` 释放）；
  `LockedChainStore`（append-only JSONL、genesis、`prev_sha256`、写入后 `fsync`、失败回滚长度）；
  `verify()` 全链重算。
- 错误码（不得改名）：`WRITER_LOCK_HELD`、`CHAIN_HASH_MISMATCH`、`FSYNC_FAILED`。
- 边界：不使用任何线程锁；双进程并写由真实文件锁裁决；异常/中断路径删除 lockfile，
  不留僵尸锁；`ledger.py` 本轮未接线（避免 S1 反向依赖，详见 T2-6 回执）。
- 版本：v1.0；提交 `f652618`；31 条独立用例。

## 7. 隔离声明

- `a2a_vec/hard_rule/` 为**独立目录**；模块导入仅限**标准库** + **包内相对导入**
  （`from .schema import …`、`from .registry import …`）。
- 无跨线 import：不 import `a2a_vec.epistemic` / `a2a_vec.schema` / `a2a_vec.store` /
  `a2a_vec.ledger` / `a2a_vec.router` / `a2a_vec.simhash`；不 import `pattern_lib` 或 S1 内部模块。
- 与 S1 只允许通过**只读文件路径**对接：`ASSERTION_INDEX.tsv`、`GATE_SUMMARY.tsv`、
  `hidden/Qxx/test_contract.py`；不 import S1 代码、不写 S1 文件。
- 不启 T3-7；不触碰正式题库 / holdout / candidate / `golden_v22` / v5 冻结件 / 生产台账 /
  `eval/RUN.lock`。

## 8. 测试口径

- 既有测试：**84 条**（`run_tests.py` 8 + `test_m1b` 23 + `test_m2` 16 + `test_m3` 33 +
  `test_m4_hg4` 4），口径见 `ERR-20261210-004`；本 CHANGELOG 不改既有测试。
- M4a 独立测试：**269 条**（`a2a_vec/tests/test_m4a.py`，T2-2～T2-6 合计）。
- 双 runtime：Python 3.9.6 与 3.11.15 均实跑全量，不以静态编译替代。
