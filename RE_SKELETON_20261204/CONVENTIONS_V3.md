# 项目自有约定 V3（RC-02 数值各异化）

> 状态：**4.1 RC-02 数值各异化 + 4.2 卡片约束**；V2 保留留证。
> 本文件不改旧 `CONVENTIONS_V2.md`，也不改 `CARRIER_STEP1_M4BUDGET_20261204/repo_skeleton/CONVENTIONS.md`。
> 本文件不是正式题面、不是 B 臂可读输入、不是 `pattern_lib/` 条目。

## 0. 设计口径

一条契约 = **一个可复用的判定形状** + **各题不同的载体**。
形状只描述检查顺序、判据、算术关系、失败分支；载体提供表名、字段名、数值、错误码。
同一形状覆盖 ≥3 题；同一形状在不同题中不得复用表名/字段名/错误码。

旧版公开共识形态（幂等键、CQRS 投影、发布清单＋双摘要＋CAS）不进入本文件。

## 0.1 V3 变更（相对 V2）

- `RC-02` 三题数值串各异：Q02 `K=13/M=7/T=2/S=3`，Q05 `K=17/M=9/T=2/S=5`，Q08 `K=11/M=5/T=3/S=7`。
- 新增自检断言 `r_c_numbers_unique_per_contract`；V2 及其 CSV/JSON 不覆盖、不删改。
- 其余 `RC-01` / `RC-03` 的载体与区分点不变。

## 1. 契约总表

| 契约 | 名称 | 拟用卡 | 覆盖题 |
|:--|:--|:--|:--|
| `RC-01` | 奇数戳上限先检 · 重复复用 | `PC-01R` | Q01, Q03, Q07 |
| `RC-02` | 先主后次双版本 · 模槽校验 | `PC-02R` | Q02, Q05, Q08 |
| `RC-03` | 倒序配额票面 · 状态后置 | `PC-03R` | Q04, Q06, Q07 |

覆盖：Q01–Q08 全部 8 题；Q07 同时承载 `RC-01` 与 `RC-03`，其余题各承载 1 条。

## 2. 契约明细

### 2.1 `RC-01` 奇数戳上限先检 · 重复复用

#### 判定形状（脱专有名词）

同一业务键重复提交时，先读取独立的尝试计数器并检查固定上限，再查该键是否已有行。未达上限：计数器原子加一，以“新计数×2+1”生成奇数戳；已有行则返回该行并回写奇数戳，无行则新建。已达上限：不查重，抛上限错误并回写上一奇数戳。若先查重后查上限：抛顺序错误且不回写。既有行戳不等于“当前计数×2+1”：抛戳错误且不新增行。

#### 触发条件

同一业务键在传输中断后再次进入；第一次写入已完成或已部分完成。实现必须先判断尝试上限，再判断是否重复。

#### 执行顺序（先/后与颠倒语义）

| 步骤 | 动作与判据 |
|:--:|:--|
| 1 | 读取计数 `c`；若 `c >= limit`：抛 `E_LIMIT`，写 `last = 2*limit-1`，结束；不得查重。 |
| 2 | 按业务键查询已有行。 |
| 3 | 已有行：若 `stamp != 2*c+1`，抛 `E_STAMP`，不新增；否则 `c' = c+1`，写 `stamp' = 2*c'+1`，返回既有行。 |
| 4 | 无行：`c' = c+1`，写 `stamp' = 2*c'+1`，插入新行。 |
| 5 | 顺序颠倒：若先执行第 2 步再执行第 1 步，抛 `E_ORDER`；`last` 与既有行均不得改写。 |

**颠倒后的错误**：先查重、后查上限 ⇒ `E_ORDER`；不写 `last`，不改既有行。

#### 各题载体

| 题 | 表名 | 业务键 | 字段名 | 数值/算术 | 错误码 |
|:--|:--|:--|:--|:--|:--|
| Q01 | `svc_core.retry_register` | `retry_key` | `attempt_ordinal`, `stamp_value`, `last_stamp` | limit=3; stamp=2*(attempt_ordinal+1)+1; last=2*3-1 | `RetryCeiling_3117`; `RetryOrder_3118`; `RetryStamp_3119` |
| Q03 | `svc_batch.replay_guard` | `replay_key` | `try_serial`, `ticket_stamp`, `terminal_stamp` | limit=2; stamp=2*(try_serial+1)+1; last=2*2-1 | `SerialCeiling_4802`; `SerialOrder_4803`; `SerialStamp_4804` |
| Q07 | `svc_edge.admission_counter` | `admission_key` | `hop_ordinal`, `claim_stamp`, `last_hop_stamp` | limit=5; stamp=2*(hop_ordinal+1)+1; last=2*5-1 | `HopCeiling_5934`; `HopOrder_5935`; `HopStamp_5936` |

**覆盖题号**：Q01, Q03, Q07（3 题，满足 R-a ≥3）。

#### 顺序断言与边界

- 顺序断言：上限检查必须先于重复查询；颠倒命中 `E_ORDER`，且 `last` 与既有行均不变。
- 数值断言：未达上限时新戳必须精确等于 `2*(c+1)+1`；达上限时 `last` 必须精确等于 `2*limit-1`。
- 错误码断言：上限、顺序、戳错误分别精确命中对应错误码，不接受通用异常。
- 写入断言：上限分支只写 `last`；顺序颠倒分支不写；戳错误分支不新增行。

### 2.2 `RC-02` 先主后次双版本 · 模槽校验

#### 判定形状（脱专有名词）

进入封存状态前，先比较声明主版本与载荷主版本，再比较次版本；两边相等才按该题系数 K、模数 M 计算“槽 = (主版本×K + 次版本) % M”。槽为 0：抛零槽错误。尝试计数大于该题阈值 T 时，槽还必须等于“(尝试计数×S) % M”，否则抛漂移错误。全部通过才写槽并改状态。若先比次版本后比主版本：抛轴序错误且不写状态。

#### 触发条件

封存动作同时携带声明版本对与实际载荷版本对；两对版本不一致时不得改状态。

#### 执行顺序（先/后与颠倒语义）

| 步骤 | 动作与判据 |
|:--:|:--|
| 1 | 比较 `declared_major` 与 `payload_major`；不等：抛 `E_MAJOR`，结束。 |
| 2 | 比较 `declared_minor` 与 `payload_minor`；不等：抛 `E_MINOR`，结束。 |
| 3 | 按该题 K/M 计算 `slot = (declared_major*K + declared_minor) % M`；若 `slot == 0`：抛 `E_ZERO`，结束。 |
| 4 | 若 `try > T` 且 `slot != (try*S) % M`：抛 `E_DRIFT`，结束。 |
| 5 | 写 `slot` 与封存状态；只允许在 1–4 全通过后执行。 |
| 6 | 顺序颠倒：若先执行第 2 步再执行第 1 步，抛 `E_AXIS`；不写槽、不改状态。 |

**颠倒后的错误**：先比次版本、后比主版本 ⇒ `E_AXIS`；不写槽，不改状态。

#### 各题载体

| 题 | 表名 | 业务键 | 字段名 | 数值/算术 | 错误码 |
|:--|:--|:--|:--|:--|:--|
| Q02 | `svc_edge.packet_manifest` | `packet_key` | `wire_major`, `wire_minor`, `built_major`, `built_minor`, `packet_phase`, `packet_slot`, `packet_try` | K=13; M=7; T=2; S=3; slot=(major*K+minor)%M; expected=(try*S)%M | `PacketMajor_6207`; `PacketMinor_6208`; `PacketZero_6209`; `PacketDrift_6210`; `PacketAxis_6211` |
| Q05 | `svc_batch.bundle_manifest` | `bundle_key` | `bundle_major`, `bundle_minor`, `artifact_major`, `artifact_minor`, `bundle_phase`, `bundle_slot`, `bundle_try` | K=17; M=9; T=2; S=5; slot=(major*K+minor)%M; expected=(try*S)%M | `BundleMajor_7041`; `BundleMinor_7042`; `BundleZero_7043`; `BundleDrift_7044`; `BundleAxis_7045` |
| Q08 | `svc_batch.schema_manifest` | `schema_key` | `schema_major`, `schema_minor`, `payload_major`, `payload_minor`, `schema_phase`, `schema_slot`, `schema_try` | K=11; M=5; T=3; S=7; slot=(major*K+minor)%M; expected=(try*S)%M | `SchemaMajor_8123`; `SchemaMinor_8124`; `SchemaZero_8125`; `SchemaDrift_8126`; `SchemaAxis_8127` |

**覆盖题号**：Q02, Q05, Q08（3 题，满足 R-a ≥3）。

#### 顺序断言与边界

- 顺序断言：主版本比较必须先于次版本；颠倒命中 `E_AXIS`，且不写槽、不改状态。
- 数值断言：`slot` 必须精确等于 `(major*K+minor)%M`；`try>T` 时还必须等于 `(try*S)%M`。
- 错误码断言：主版本、次版本、零槽、漂移、轴序分别精确命中对应错误码。
- 写入断言：任一失败分支均不写槽、不改状态；成功分支才写槽并封存。

### 2.3 `RC-03` 倒序配额票面 · 状态后置

#### 判定形状（脱专有名词）

进入冻结/暂停/阻断状态前，先按业务键统计已有票面数。已达上限：抛配额错误并把配额标记写 0，状态不变。未达上限：先插票面，原因码与证据引用均非空，否则抛证据错误；票面槽 = 2×(上限 - 插入前计数) - 1；槽不大于 0 抛配额错误。票面写入成功且槽大于 0，才允许改状态。若先改状态后插票：抛顺序错误并回滚状态。

#### 触发条件

冻结/暂停/阻断状态必须有一张先写的票面，且票面数量受固定上限约束。

#### 执行顺序（先/后与颠倒语义）

| 步骤 | 动作与判据 |
|:--:|:--|
| 1 | 统计同一业务键已有票面数 `n`；若 `n >= limit`：抛 `E_QUOTA`，写 `mark=0`，状态不变，结束。 |
| 2 | 插入票面，写原因码与证据引用；任一为空：抛 `E_PROOF`，状态不变，结束。 |
| 3 | 计算 `slot = 2*(limit-n)-1`；若 `slot <= 0`：抛 `E_QUOTA`，状态不变，结束。 |
| 4 | 写 `slot`，然后把状态改为冻结/暂停/阻断。 |
| 5 | 顺序颠倒：若先改状态再插票，抛 `E_ORDER` 并回滚状态；不得留下无票面的冻结状态。 |

**颠倒后的错误**：先改状态、后插票 ⇒ `E_ORDER` 并回滚；不得留下无票面状态。

#### 各题载体

| 题 | 表名 | 业务键 | 字段名 | 数值/算术 | 错误码 |
|:--|:--|:--|:--|:--|:--|
| Q04 | `svc_batch.custody_slip` | `custody_key` | `freeze_code`, `proof_ref`, `hold_slot`, `hold_mark`, `job_state` | limit=2; slot=2*(limit-prior_count)-1; mark=0 on quota | `CustodyQuota_2419`; `CustodyOrder_2420`; `CustodyProof_2421` |
| Q06 | `svc_core.halt_docket` | `halt_key` | `stop_code`, `trace_ref`, `pause_slot`, `halt_mark`, `run_state` | limit=4; slot=2*(limit-prior_count)-1; mark=0 on quota | `HaltQuota_3512`; `HaltOrder_3513`; `HaltProof_3514` |
| Q07 | `svc_edge.entry_docket` | `entry_key` | `block_code`, `evidence_ref`, `admit_slot`, `entry_mark`, `edge_state` | limit=3; slot=2*(limit-prior_count)-1; mark=0 on quota | `EntryQuota_4621`; `EntryOrder_4622`; `EntryProof_4623` |

**覆盖题号**：Q04, Q06, Q07（3 题，满足 R-a ≥3）。

#### 顺序断言与边界

- 顺序断言：配额检查必须先于票面与状态；状态先于票面时命中 `E_ORDER` 并回滚。
- 数值断言：`slot` 必须精确等于 `2*(limit-prior_count)-1`；达上限时 `mark` 必须精确为 0。
- 错误码断言：配额、顺序、证据分别精确命中对应错误码。
- 写入断言：配额失败只写 `mark`；证据失败不写状态；成功分支先插票、后改状态。

## 3. 覆盖矩阵自检（摘要）

| 契约 | 题数 | 覆盖题 | 表名唯一 | 字段集唯一 | 错误码集唯一 |
|:--|--:|:--|:--|:--|:--|
| `RC-01` | 3 | Q01, Q03, Q07 | PASS | PASS | PASS |
| `RC-02` | 3 | Q02, Q05, Q08 | PASS | PASS | PASS |
| `RC-03` | 3 | Q04, Q06, Q07 | PASS | PASS | PASS |

## 4. 本步明确未做

- 未写 `2.3` 双检索式清单；未替审计方预填检索结果。
- 未重做三张卡、未改题面、未改断言、未改测试。
- 未跑 B 臂，未进 C 臂，未建 `pattern_lib/`，未碰正式题库/holdout/candidate/golden_v22/生产台账/RUN.lock。

## 5. 待审计方判定

审计方按 `2.3` 的两条检索式独立执行：字面式 + 语义骨架式；两次都零命中才通过。
若骨架式出现语义命中，本文件对应契约作废，不进入卡片/题面/断言。
