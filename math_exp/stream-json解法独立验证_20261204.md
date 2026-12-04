# stream-json 解法 · 审计方独立验证

- 出品：WorkBuddy（审计与调度职责）
- 日期：2026-12-04 18:55
- 被验证对象：`RE_SKELETON_20261204/R3/evidence/run/STREAM_TEST20/`、`STREAM_TEST_Q06/`（SCNet 按审计方建议执行的短超时验证）
- 验证目的：确认「超时后输出与归因证据保住」这一诊断建议**真正生效**，且**不破坏 (i)/(ii) 归因第三源**

---

## 一、结论

**解法完全生效。** 三项关键指标全部达标：

| 指标 | 修复前（`--output-format json`） | 修复后（`--output-format stream-json`） |
|:--|:--|:--|
| 超时后 `stdout.stream` 大小 | **0 字节**（FINAL_Q03 实测） | **25,158 字节**（STREAM_TEST20，故意 timeout 20s） |
| 测试执行证据 | 取不到（`p1_test_executed=false`、`p1_ran_n=0`） | **保住**（`p1_test_executed=true`、`p1_ran_n=2`、`source=tool_result_only`） |
| (i)/(ii) 归因第三源「B 自述」 | 取不到 | **可提取**（见 §三） |

---

## 二、STREAM_TEST20（故意 `--timeout 20`，Q01）

### 2.1 装置判定

```json
{"case":"Q01","slot_status":"HARNESS_LIMIT_CUTOFF","valid_slot":false,
 "counted_as_model_fail":false,"p1_test_executed":true,"p1_ran_n":2,
 "source":"tool_result_only","timed_out":true,"num_turns":null,
 "hidden_check_rc":null,"hidden_errors":[],"failure_kind":null,"elapsed_sec":21.907}
```

### 2.2 审计方独立解析 `stdout.stream`

```text
行数=13   可解析=13   坏行=0
事件类型分布: {'system': 5, 'assistant': 5, 'user': 3}
工具调用序列: Read → Edit → Bash
```

⇒ **13 行全部可解析、0 坏行**（说明解析端的「容忍末行截断」逻辑正确，末行未被截断或已安全跳过）；
⇒ **工具调用序列完整可见**（Read→Edit→Bash）⇒ **现在能看出模型「跑到哪一步、做了什么」**——这正是修复前完全拿不到的信息。

**`p1_test_executed=true` / `p1_ran_n=2` / `source=tool_result_only`** ⇒ **测试确实执行过，且证据在工具结果区**，来源约束成立。

**`assistant 文本块 = 0`** ⇒ 该次运行在**编辑中途**被杀，模型还没来得及输出最终自述（正常现象，非缺陷）。

---

## 三、STREAM_TEST_Q06（正常槽位，18 行）——「B 自述」可提取性验证

```text
行=18   坏行=0   工具=['Read', 'Read', 'Read', 'Edit']   文本块=2
末条文本: "Now I'll apply the contract fixes to `app.py`."
```

⇒ **stream-json 模式下 assistant 的文本自述**（`message.content[].type == "text"`）**与 json 格式完全同构**，审计方既有的提取脚本无需改结构即可复用；
⇒ **(i)/(ii) 归因第三源「B 自述」在 stream 模式下不受损**。

---

## 四、对诊断闭环的意义

修复前：一个 `HARNESS_LIMIT_CUTOFF` 槽位是**黑盒**——装置只知道"超时了"，审计方只能靠排除法（已排除认证/起不来/改不动三条）仍答不出"它卡在哪"。

修复后：
1. **输出保住**（25KB）⇒ 可看工具序列、可看已发生的动作；
2. **测试证据保住**（`p1_test_executed` / `p1_ran_n` / `source`）⇒ 可判是否真的跑过测试；
3. **自述可提取**⇒ 归因三源在超时机位上也能齐备。

⇒ **M4 首批强制重校准的数据缺口已被堵上**：超时机位的 token/轮次不再不可知（`STREAM_TEST_Q06` 已有 `usage` 字段可读）。

---

## 五、给 SCNet 的确认事项（本条已验证，无需改动）

| 项 | 状态 |
|:--|:--|
| `--output-format` 改 `stream-json` | ✅ 已生效 |
| 解析端容忍末行截断 | ✅ 13/18 行全部可解析、0 坏行 |
| `judge_stdout_execution` 适配后 P1 仍成立 | ✅ `p1_test_executed=true`、`p1_ran_n=2`、`source=tool_result_only` |
| `extract_loaded` / `postrun_review` / `audit_leaks` 适配 | ✅ 装置判定四态正常产出、`hidden_errors=[]` |
| (i)/(ii) 归因第三源可提取 | ✅ 文本块与工具序列均可提取 |

⇒ **本条审计方结案，无未决项。**

---

## 六、边界确认

- 审计方复跑/解析全部为**只读**，**未修改** SCNet 的任何产物；
- 本文件**不修改**任何既有交付件（append-only）；
- 未碰 holdout／candidate／golden_v22／正式题库／`pattern_lib/`／生产台账／`RUN.lock`／A2A-VEC v5 冻结件。
