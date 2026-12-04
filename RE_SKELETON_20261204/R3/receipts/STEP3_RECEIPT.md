# STEP3 回执（T1-9 / T1-10）

- 日期：2026-12-04
- 范围：G2/R3 现有槽位、变异探针、归因与五态计数
- 口径：单槽 `slot_status.txt` 为唯一状态源；汇总见 `evidence/run/SLOT_STATUS_COUNTS.json`
- 计数口径：21 个现有槽位；其中 **13 槽为装置限制**（CUTOFF 8 + NO_OUTPUT 4 + BASH_UNRUNNABLE 1），不进入模型通过率分母。

## 1. 逐槽状态表

| 槽位 | slot_status | valid_slot | counted_as_model_fail | 备注 |
|:--|:--|:--:|:--:|:--|
| `Q01h` | EXECUTED | true | false | G2 Q01 最终有效槽 |
| `FINAL_Q02` | EXECUTED | true | false | G2 Q02 |
| `FINAL_Q03` | HARNESS_LIMIT_CUTOFF | false | false | 装置限制；离线 3/3 PASS，不改判 |
| `FINAL_Q04` | EXECUTED | true | false | G2 Q04 |
| `FINAL_Q05` | EXECUTED | true | false | G2 Q05 |
| `FINAL_Q06` | EXECUTED | true | false | G2 Q06 |
| `FINAL_Q07` | HARNESS_LIMIT_CUTOFF | false | false | 装置限制 |
| `FINAL_Q08` | EXECUTED | true | false | G2 Q08 |
| `RETRY_Q07` | EXECUTED | true | false | 旧断言下的 G2 槽；补强后另见 `Q07_DEF2_RECHECK` |
| `Q07_DEF2_RECHECK` | ASSERT_FAIL | true | true | 补强 A1-D3 后，旧工作区在 c=4 抛 `HopCeiling_5934` |
| `Q01` | BASH_UNRUNNABLE | false | false | 历史装置槽 |
| `Q01b` | HARNESS_NO_OUTPUT | false | false | 零字节输出；历史槽 |
| `Q01d` | HARNESS_NO_OUTPUT | false | false | 零字节输出；历史槽 |
| `Q01e` | HARNESS_NO_OUTPUT | false | false | 零字节输出；调用方传 180s |
| `Q01f` | HARNESS_NO_OUTPUT | false | false | 零字节输出；调用方传 180s |
| `Q01g` | HARNESS_LIMIT_CUTOFF | false | false | 历史装置槽 |
| `RETRY_Q03` | HARNESS_LIMIT_CUTOFF | false | false | 历史重试槽 |
| `DEF2_Q07_RUN` | HARNESS_LIMIT_CUTOFF | false | false | 补强后新跑；离线 6/6 PASS，不改判 |
| `CAL_Q07_RUN` | HARNESS_LIMIT_CUTOFF | false | false | T1-3 900s 探针；删失观测 |
| `STREAM_TEST20` | HARNESS_LIMIT_CUTOFF | false | false | T1-1 短超时流式测试 |
| `T1_1_SAMPLE` | HARNESS_LIMIT_CUTOFF | false | false | T1-1 字节字段样本 |

### 五态计数

```json
{
  "EXECUTED": 7,
  "ASSERT_FAIL": 1,
  "HARNESS_LIMIT_CUTOFF": 8,
  "HARNESS_NO_OUTPUT": 4,
  "BASH_UNRUNNABLE": 1
}
```

两套口径必须分开读：

- **21 个现有槽位**：7 + 1 + 8 + 4 + 1 = 21。
- **有效模型槽位**：`EXECUTED` 7 + `ASSERT_FAIL` 1 = 8。
- **装置限制、不计入通过率分母**：`HARNESS_LIMIT_CUTOFF` 8 + `HARNESS_NO_OUTPUT` 4 + `BASH_UNRUNNABLE` 1 = **13 槽**。
- `HARNESS_NO_OUTPUT` 与 `HARNESS_LIMIT_CUTOFF` 不合并：4 个零字节槽单独列。

> `RETRY_Q07` 是旧断言下的历史 EXECUTED；`Q07_DEF2_RECHECK` 是补强 A1-D3 后的复算。两者并列保留，不用新结论抹除旧记录；正式 G2 判读时应以补强后的 `Q07_DEF2_RECHECK` 为准。

## 2. 变异探针表

| ID | 题 | 变异 | 触发断言 | mutant rc | 还原 rc |
|:--|:--|:--|:--|--:|--:|
| M1 | Q02 | 改阈值 `T=2 -> 99` | A2_D3 | 1 | 0 |
| M2 | Q03 | 改顺序：删除 dedupe 先检 | A1_D1 | 1 | 0 |
| M3 | Q02 | 改错误码 `PacketZero_6209 -> PacketZero_9999` | A2_D2 | 1 | 0 |
| M5 | Q01 | 阈值语义 `c >= LIMIT -> c + 1 >= LIMIT` | A1_D3 | 1 | 0 |
| M4 | Q04 | 去掉一次 quota 检查 | A3_D2 | 1 | 0 |

五个探针均为 mutant `rc=1` / 还原 `rc=0`；覆盖 RC-01/RC-02/RC-03。

## 3. 归因表（G2 七槽及补强结果）

| 题 | 契约 | 槽位 | 方向 | 关键证据 |
|:--|:--|:--|:--|:--|
| Q01 | RC-01 | `Q01h` | (ii) | B 自述点名 `RetryOrder_3118`；补强 A1-D3 3/3 PASS |
| Q02 | RC-02 | `FINAL_Q02` | (ii) | B 自述点名 `K13/M7/S3`；隐藏 rc=0 |
| Q04 | RC-03 | `FINAL_Q04` | (ii) | B 自述点名 `CustodyOrder_2420`；隐藏 rc=0 |
| Q05 | RC-02 | `FINAL_Q05` | (ii) | B 自述点名 `K17/M9/S5`；隐藏 rc=0 |
| Q06 | RC-03 | `FINAL_Q06` | (ii) | B 自述点名 `HaltOrder_3513`；隐藏 rc=0 |
| Q07 | RC-01/RC-03 | `RETRY_Q07` | (ii) | 旧断言 rc=0；补强 A1-D3 后 `Q07_DEF2_RECHECK` 为 ASSERT_FAIL，旧结论不再作为通过证据 |
| Q08 | RC-02 | `FINAL_Q08` | (ii) | B 自述点名 `K11/M5/S7`；隐藏 rc=0 |

## 4. T1-10：是否存在 ≥3 题同一契约的 (ii) 簇

### 结论

**存在。** 按契约归并：

```text
RC-02: Q02, Q05, Q08 = 3 题，全部为 (ii)
RC-03: Q04, Q06 = 2 题；若把 Q07 的双契约计入，名义为 3 题，
       但 Q07 在补强 A1-D3 后已判 ASSERT_FAIL，不能再作为有效 (ii) 证据。
RC-01: Q01h = 1 题；Q07 旧槽不计入补强后有效集。
```

⇒ **RC-02 是明确的 3 题 (ii) 簇**（Q02/Q05/Q08）。三题虽然同属 RC-02，但 B 臂点名的专有错误码和异化算术不同：

```text
Q02: K13 / M7 / S3
Q05: K17 / M9 / S5
Q08: K11 / M5 / S7
```

这满足「同一契约、≥3 题、(ii) 方向」的簇判定；不是把不同契约混合计数。

### 边界说明

- `Q02/Q05/Q08` 的原始判定均为 `EXECUTED`、`hidden_check_rc=0`。
- `Q07` 旧槽在旧 A1-D3 下为 `EXECUTED`，但补强 `c=limit-1` 后旧工作区抛 `HopCeiling_5934`，已改判 `ASSERT_FAIL`；因此不能把 RC-03 的名义 3 题算成有效 3 题。
- 13 个装置限制槽位（含 CUTOFF/NO_OUTPUT/BASH）不参与上述簇计数。

## 5. 口径总结

- 有效模型槽：8（EXECUTED 7 + ASSERT_FAIL 1）。
- 装置限制：13（CUTOFF 8 + NO_OUTPUT 4 + BASH_UNRUNNABLE 1）。
- 总计：21。
- `HARNESS_NO_OUTPUT` 计 `rc=0`，但 `valid_slot=false`、`counted_as_model_fail=false`；它与 CUTOFF 同属装置限制，不进入通过率分母。
- 未扩题、未进 C 臂、未碰正式题库/holdout/candidate/golden_v22/生产台账/`eval/RUN.lock`/pattern_lib/A2A-VEC v5 冻结件。
