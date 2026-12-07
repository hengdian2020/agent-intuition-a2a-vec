# M4a T2-1 交付说明（v1.0-rc1）

- 版本：`M4A-TASK-20261204-v1.0-rc1`
- 状态：**RELEASE CANDIDATE 1（RC1）· 待 Qoder 审阅、何工批准**
- 交付对象：WorkBuddy / Qoder 的 T2-1 审阅包
- **不是已签 v1.0**：C1 未签，`a2a_vec/hard_rule/` 未创建，T2-2 未开工。
- 文件名保持不变：`M4a_任务卡_20261204.md`、`M4a_覆盖矩阵_20261204.md`；只更新文档内部版本号。

## 1. 本包包含

| 文件 | 作用 |
|:--|:--|
| `A2A-VEC/M4a_任务卡_20261204.md` | 任务卡正文：B1–B5、C1–C6、负例与签认栏 |
| `A2A-VEC/M4a_覆盖矩阵_20261204.md` | 覆盖矩阵、断言/载体锚定、N-B5 取数路径、两层口径 |
| `A2A-VEC/M4a_交付说明_v1.0-rc1_20261205.md` | 本说明与交付清单 |

## 2. 三项必改已落盘

### ① 来源更正

- 断言编号唯一来源更正为 `RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv`。
- `RE_SKELETON_20261204/CONTRACT_COVERAGE_V3.csv` 只提供契约、载体、字段、数值、错误码，**不提供断言编号**。
- N-B5-01/03/05 的取数路径已写到覆盖矩阵 §4.2：
  - N-B5-01：`scope.assertion_ids` 与 hidden 实际集合均按 `ASSERTION_INDEX.tsv` 归一化，`actual - scope` 非空即拒；
  - N-B5-03：`Evidence.assertion_ids` 与 `ScopeRef.assertion_ids` 必须集合相等（1:1）；
  - N-B5-05：对称差非空即拒，Q07 必须同时含 A1/A3。

### ② A1/A2/A3 ↔ RC-01/02/03 映射

覆盖矩阵 §4.1 已写死：

| 断言族 | 契约 | 题 | 断言数 |
|:--|:--|:--|--:|
| A1 | RC-01 | Q01/Q03/Q07 | 9 |
| A2 | RC-02 | Q02/Q05/Q08 | 12 |
| A3 | RC-03 | Q04/Q06/Q07 | 9 |
| **合计** | **3** | **Q01–Q08** | **30** |

三元组唯一性：主键 `(question, contract, assertion)`；30 行与 30 个 `method` 全唯一；`(contract, assertion)` 只有 10 个模式，跨题重复是设计使然，不能去重成 10 条；Q07 承载 A1/A3 共 6 条，不是 A4。

### ③ 断言维度 vs 契约路径错误码

覆盖矩阵 §4.3 已写透两层：

| 层 | 标识 | 来源 | 用途 |
|:--|:--|:--|:--|
| 断言维度层 | A1/A2/A3 + D1–D4 + question，如 `test_A1_D2_Q01` | `ASSERTION_INDEX.tsv` | 测试方法、Evidence.assertion_ids、粒度/依赖集合 |
| 契约路径层 | RC-01/02/03 + question + table/fields/numbers + error_codes | `CONTRACT_COVERAGE_V3.csv` | ScopeRef、载体签名、假锚机检、错误码断言 |

已明确：A2 是 4 条断言 / 每载体 5 个错误码；A3 是 3 条断言 / 3 个错误码，其中 proof 码不另立 D4；A1 的 D3 同时承载上限/戳/回写路径。**不得用错误码数量反推断言数，也不得为凑数拆出新断言。**

## 3. C1–C6 状态

| ID | 状态 |
|:--|:--|
| C1 何工批准 + 锁死 `a2a_vec/hard_rule/` | **待批** |
| C2 M3 C2–C5 实物复核 | **待 T2-8** |
| C3 覆盖矩阵 + 负例预注册 | **RC1 已配套** |
| C4 五哈希实算 + `BASELINE.lock` | **待 T2-9** |
| C5 与 S1 物理隔离 | **待 T2-10** |
| C6 与 S1 错峰 | **S1 已闭合** |

> RC1 仅供审阅，不构成 C1 签认；C1 未签前不得创建 `a2a_vec/hard_rule/`，不得启动 T2-2。

## 4. 边界声明

- 仅修改文档，未改动任何代码。
- 未创建 `a2a_vec/hard_rule/`。
- 未修改 `CONTRACT_COVERAGE_V3.csv`、`ASSERTION_INDEX.tsv`、`GATE_SUMMARY.tsv`、`PC-01R/02R/03R` 卡。
- 未修改 M1–M3 的 71 条既有测试、冻结件、正式题库/holdout/candidate/golden_v22、生产台账、`eval/RUN.lock`。
- 未启动正式跑批。
