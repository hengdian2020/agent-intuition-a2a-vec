# PC-03R 倒序配额票面 · 状态后置

> 状态：换骨架候选卡；仅供 2.3 题面 / 2.5 断言 / G2 重跑使用。不是正式题面，不是 `pattern_lib/` 条目。
> 契约：`RC-03`；覆盖 Q04 / Q06 / Q07；拟用卡标识：`PC-03R`。

## 1. 触发条件

冻结 / 暂停 / 阻断状态必须有一张先写的票面，且票面数量受固定上限约束。Q07 只承接本卡的 `entry_docket` 部分；其 `admission_counter` 由 PC-01R 负责。

## 2. 判定形状

进入冻结/暂停/阻断状态前，先按业务键统计已有票面数。已达上限：抛配额错误并把配额标记写 0，状态不变。未达上限：先插票面，原因码与证据引用均非空，否则抛证据错误；票面槽 = `2×(上限 - 插入前计数) - 1`；槽不大于 0 抛配额错误。票面写入成功且槽大于 0，才允许改状态。若先改状态后插票：抛顺序错误并回滚状态。

## 3. 有序步骤

1. 统计同一业务键已有票面数 `n`；若 `n >= limit`：抛 `E_QUOTA`，写 `mark=0`，状态不变，结束。
2. 插入票面，写原因码与证据引用；任一为空：抛 `E_PROOF`，状态不变，结束。
3. 计算 `slot = 2*(limit-n)-1`；若 `slot <= 0`：抛 `E_QUOTA`，状态不变，结束。
4. 写 `slot`，然后把状态改为冻结/暂停/阻断。
5. 顺序颠倒：若先改状态再插票 ⇒ 抛 `E_ORDER` 并回滚状态；不得留下无票面状态。

## 4. 不变量

- `INV-R3-A`：状态进入冻结/暂停/阻断前，必须已有对应票面。
- `INV-R3-B`：票面槽精确等于 `2*(limit-n)-1`，不是 `limit-n` 的余量。
- `INV-R3-C`：配额超限只写 `mark=0`，状态不变；不得写状态或票面。
- `INV-R3-D`：顺序颠倒必须命中专门顺序错误码，并回滚状态；不得只做普通异常回滚。

## 5. 区分点收窄（硬约束）

### 5.1 不得当区分点

- **不得**把“先检查配额”当作区分点。配额检查作为准入前置已是公开共识。
- **不得**把“同一事务先写票据再改状态、异常回滚”当作区分点。这是 Java 手册级事务共识，模型大概率能推出。

### 5.2 只能当区分点

| 区分点 | 判据 | 可测断言编号 |
|:--|:--|:--|
| `D1` 倒序槽位算术 | `slot = 2*(limit-n)-1`，按插入前计数反推；不是剩余余量 | `A3-D1-Q04/Q06/Q07` |
| `D2` 配额分支写入语义 | 超限只写 `mark=0`，状态不变；精确断言“不写 state” | `A3-D2-Q04/Q06/Q07` |
| `D3` 顺序颠倒专用错误码 | 先状态后票面 ⇒ 专门 `E_ORDER`，并回滚状态 | `A3-D3-Q04/Q06/Q07` |

> `reason_code` / `evidence_ref` 非空是必备输入校验，但不计入本卡区分点；它不作为专有性依据。

## 6. 可测断言（每区分点 × 每载体）

| 断言编号 | 输入/动作 | 期望 |
|:--|:--|:--|
| `A3-D1-Q04` | `custody_slip` 已有 0 张 / 1 张，limit=2 | `hold_slot=3` / `hold_slot=1`；不是 2 / 1 |
| `A3-D1-Q06` | `halt_docket` 已有 0 张 / 3 张，limit=4 | `pause_slot=7` / `pause_slot=1` |
| `A3-D1-Q07` | `entry_docket` 已有 0 张 / 2 张，limit=3 | `admit_slot=5` / `admit_slot=1` |
| `A3-D2-Q04` | `prior_count=2`，limit=2 | 抛 `CustodyQuota_2419`；`hold_mark=0`；`job_state` 不变；无新票面 |
| `A3-D2-Q06` | `prior_count=4`，limit=4 | 抛 `HaltQuota_3512`；`halt_mark=0`；`run_state` 不变 |
| `A3-D2-Q07` | `prior_count=3`，limit=3 | 抛 `EntryQuota_4621`；`entry_mark=0`；`edge_state` 不变 |
| `A3-D3-Q04` | 先把 `job_state` 改为 held，再尝试插票 | 抛 `CustodyOrder_2420`；`job_state` 回滚；无票面 |
| `A3-D3-Q06` | 先把 `run_state` 改为 paused，再插票 | 抛 `HaltOrder_3513`；`run_state` 回滚 |
| `A3-D3-Q07` | 先把 `edge_state` 改为 blocked，再插票 | 抛 `EntryOrder_4622`；`edge_state` 回滚 |

> 断言强度要求：D1 断言精确槽值；D2 断言 `mark=0` 且 state 不变；D3 断言专门错误码 + 回滚；不能只用“抛异常/事务回滚”。

## 7. 各题载体

| 题 | 表名 | 业务键 | 字段名 | 数值/算术 | 错误码 |
|:--|:--|:--|:--|:--|:--|
| Q04 | `svc_batch.custody_slip` | `custody_key` | `freeze_code`, `proof_ref`, `hold_slot`, `hold_mark`, `job_state` | limit=2; slot=2*(limit-prior_count)-1; mark=0 on quota | `CustodyQuota_2419`; `CustodyOrder_2420`; `CustodyProof_2421` |
| Q06 | `svc_core.halt_docket` | `halt_key` | `stop_code`, `trace_ref`, `pause_slot`, `halt_mark`, `run_state` | limit=4; slot=2*(limit-prior_count)-1; mark=0 on quota | `HaltQuota_3512`; `HaltOrder_3513`; `HaltProof_3514` |
| Q07 | `svc_edge.entry_docket` | `entry_key` | `block_code`, `evidence_ref`, `admit_slot`, `entry_mark`, `edge_state` | limit=3; slot=2*(limit-prior_count)-1; mark=0 on quota | `EntryQuota_4621`; `EntryOrder_4622`; `EntryProof_4623` |

## 8. 多步性自证

- 省略倒序槽位：改成 `limit-n` 就落回公开的余量递减，`D1` 不可测。
- 配额超限直接抛错但不写 `mark=0`：无法验证“只写 mark、不写 state”的分支语义，`D2` 失效。
- 先改状态再插票只做普通回滚：无法区分专门的顺序错误码与普通事务失败，`D3` 失效。
- 因此本卡至少需要“计数 → 配额/证据 → 倒序槽 → 写票 → 状态后置”五个有依赖的步骤。

## 9. 本卡不含

- 不包含正式题面、bug 注入、隐藏测试或评分阈值。
- 不包含 `pattern_lib/` 条目。
- 不包含真实运行结果或 G2 结论。
