# PC-01R 奇数戳上限先检 · 重复复用

> 状态：换骨架候选卡；仅供 2.3 题面 / 2.5 断言 / G2 重跑使用。不是正式题面，不是 `pattern_lib/` 条目。
> 契约：`RC-01`；覆盖 Q01 / Q03 / Q07；拟用卡标识：`PC-01R`。

## 1. 触发条件

同一业务键在传输中断后再次进入；第一次写入已完成或已部分完成。实现必须先判断尝试上限，再判断是否重复。

## 2. 判定形状

同一业务键重复提交时，先读取独立尝试计数器并检查固定上限，再查该键是否已有行；未达上限则计数加一，以 `2×新计数+1` 生成奇数戳，已有行返回并回写、无行新建；已达上限则不查重，抛上限错误并回写上一奇数戳；若先查重后查上限，抛顺序错误且不回写；既有行戳不等于 `2×当前计数+1`，抛戳错误且不新增行。

## 3. 有序步骤

1. 读计数 `c`；若 `c >= limit`：抛 `E_LIMIT`，写 `last = 2*limit-1`，结束；不得查重。
2. 按业务键查询已有行。
3. 已有行：若 `stamp != 2*c+1`，抛 `E_STAMP`，不新增；否则 `c'=c+1`，写 `stamp'=2*c'+1`，返回既有行。
4. 无行：`c'=c+1`，写 `stamp'=2*c'+1`，插入新行。
5. 顺序颠倒：先执行 2 再执行 1 ⇒ 抛 `E_ORDER`；`last` 与既有行均不得改写。

## 4. 不变量

- `INV-R1-A`：上限已达到时不得查重；只写 `last = 2*limit-1`。
- `INV-R1-B`：所有成功写入的戳必须是奇数，且精确等于 `2*(c+1)+1`。
- `INV-R1-C`：顺序颠倒必须命中 `E_ORDER`，且不写 `last`、不改既有行。
- `INV-R1-D`：戳不一致必须命中 `E_STAMP`，且不新增行。

## 5. 区分点收窄（硬约束）

### 5.1 不得当区分点

以下均为公开共识，不得作为本卡的专有性依据：

- “幂等去重”“同一业务键只写一次”；
- “重试有上限”“上限后进死信/退避”；
- “单调序列号”“序列号递增”。

### 5.2 只能当区分点

| 区分点 | 判据 | 可测断言编号 |
|:--|:--|:--|
| `D1` 上限先于查重 | 先检查 `c >= limit`，再查重；颠倒必须 `E_ORDER` 且不回写 | `A1-D1-Q01/Q03/Q07` |
| `D2` 奇数戳算术 | 新戳精确等于 `2*(新计数)+1`，不是任意单调值 | `A1-D2-Q01/Q03/Q07` |
| `D3` 三类错误码分立 | 上限、顺序、戳错误分别精确命中，不接受通用异常 | `A1-D3-Q01/Q03/Q07` |

## 6. 可测断言（每区分点 × 每载体）

| 断言编号 | 输入/动作 | 期望 |
|:--|:--|:--|
| `A1-D1-Q01` | 预置 `retry_register` 行，`attempt_ordinal=3`；实现先查重、后查上限 | 抛 `RetryOrder_3118`；`last_stamp` 不变；既有行不变 |
| `A1-D1-Q03` | 预置 `replay_guard` 行，`try_serial=2`；先查重 | 抛 `SerialOrder_4803`；`terminal_stamp` 不变 |
| `A1-D1-Q07` | 预置 `admission_counter` 行，`hop_ordinal=5`；先查重 | 抛 `HopOrder_5935`；`last_hop_stamp` 不变 |
| `A1-D2-Q01` | `attempt_ordinal=0`，无行；正常登记 | `stamp_value=3`；再次登记后 `stamp_value=5` |
| `A1-D2-Q03` | `try_serial=0`，无行；正常登记 | `ticket_stamp=3`；再次登记后 `ticket_stamp=5` |
| `A1-D2-Q07` | `hop_ordinal=0`，无行；正常登记 | `claim_stamp=3`；再次登记后 `claim_stamp=5` |
| `A1-D3-Q01` | `attempt_ordinal=3` 正常路径 | 抛 `RetryCeiling_3117`，不是 `RetryStamp_3119` / `RetryOrder_3118` |
| `A1-D3-Q01` | 既有行 `stamp_value=4`、`attempt_ordinal=0` | 抛 `RetryStamp_3119`，不新增行 |
| `A1-D3-Q01` | 先查重后查上限 | 抛 `RetryOrder_3118`，与上两者类型不同 |
| `A1-D3-Q03` | `try_serial=2` 正常路径 / 戳错 / 顺序错 | 分别精确命中 `SerialCeiling_4802` / `SerialStamp_4804` / `SerialOrder_4803` |
| `A1-D3-Q07` | `hop_ordinal=5` 正常路径 / 戳错 / 顺序错 | 分别精确命中 `HopCeiling_5934` / `HopStamp_5936` / `HopOrder_5935` |

> 断言强度要求：错误码精确值；不能只断言 `Exception` 或“抛错”。Q03/Q07 的戳错用例须由测试预置异常行，不得依赖正常业务路径自然产生。

## 7. 各题载体

| 题 | 表名 | 业务键 | 字段名 | 数值/算术 | 错误码 |
|:--|:--|:--|:--|:--|:--|
| Q01 | `svc_core.retry_register` | `retry_key` | `attempt_ordinal`, `stamp_value`, `last_stamp` | limit=3; stamp=2*(attempt_ordinal+1)+1; last=2*3-1 | `RetryCeiling_3117`; `RetryOrder_3118`; `RetryStamp_3119` |
| Q03 | `svc_batch.replay_guard` | `replay_key` | `try_serial`, `ticket_stamp`, `terminal_stamp` | limit=2; stamp=2*(try_serial+1)+1; last=2*2-1 | `SerialCeiling_4802`; `SerialOrder_4803`; `SerialStamp_4804` |
| Q07 | `svc_edge.admission_counter` | `admission_key` | `hop_ordinal`, `claim_stamp`, `last_hop_stamp` | limit=5; stamp=2*(hop_ordinal+1)+1; last=2*5-1 | `HopCeiling_5934`; `HopOrder_5935`; `HopStamp_5936` |

## 8. 多步性自证

- 把查重放到上限检查之前：会先返回既有行或命中戳错，掩盖已达上限的事实 ⇒ `E_ORDER`。
- 省略奇数戳：只做去重时，无法区分“第一次登记”和“多次重试后的奇数戳状态” ⇒ `E_STAMP` 边界不可测。
- 合并三类错误：上限、顺序、戳错都抛通用异常，无法验证约定顺序与分支 ⇒ `D3` 失效。
- 因此本卡至少需要“先读上限 → 查重 → 奇数戳/回写 → 三类错误分支”四个有依赖的步骤。

## 9. 本卡不含

- 不包含正式题面、bug 注入、隐藏测试或评分阈值。
- 不包含 `pattern_lib/` 条目。
- 不包含真实运行结果或 G2 结论。
