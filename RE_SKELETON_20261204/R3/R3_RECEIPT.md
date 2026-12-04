# R3 · 2.3–2.6 执行回执（2026-12-04）

## 0. 交付范围

- 8 题：Q01–Q08；30 条隐藏断言（RC-01 3×3 / RC-02 4×3 / RC-03 3×3）。
- 已完成：2.3 题面/断言重做、判据三关、2.5 五个变异探针、2.6 B 臂重跑（Q01h 标定 + Q02–Q08）。
- DEF2 补强：RC-01 三题 `A1-D3` 各补 `c = limit-1` 边界；旧 `RETRY_Q07` 工作区复算改判 `ASSERT_FAIL`；补强后新起的 `DEF2_Q07_RUN` 仍为 `HARNESS_LIMIT_CUTOFF`（303.8s；离线 6/6 PASS，不改判）。Q03 仍为 `HARNESS_LIMIT_CUTOFF`。
- 未完成：无新增范围；旧 `RETRY_Q07` 的 B 臂实现被补强断言判为 `ASSERT_FAIL`，这是本件审计发现的真实偏离；补强后新跑 `DEF2_Q07_RUN` 因 300s 墙钟仍为 CUTOFF。

## 1. 逐槽 slot_status

| 题号 | 槽位 | 状态 | 步数 | input/output token | 墙钟(s) | 判定依据 |
|:--|:--|:--|--:|:--|--:|:--|
| Q01 | `Q01h` | **EXECUTED** | 15 | 56953/4633 | 42.913 | hidden_check_rc=0；p1_test_executed=true；source=tool_result_only |
| Q02 | `FINAL_Q02` | **EXECUTED** | 14 | 64585/6782 | 84.023 | hidden_check_rc=0；p1_test_executed=true；source=tool_result_only |
| Q03 | `FINAL_Q03` | **HARNESS_LIMIT_CUTOFF** | — | — | 301.199 | timed_out=true；exit_code=-9；300s 墙钟；p1=false；不计模型未通过 |
| Q04 | `FINAL_Q04` | **EXECUTED** | 11 | 60695/11146 | 89.309 | hidden_check_rc=0；p1_test_executed=true；source=tool_result_only |
| Q05 | `FINAL_Q05` | **EXECUTED** | 13 | 45670/4992 | 44.08 | hidden_check_rc=0；p1_test_executed=true；source=tool_result_only |
| Q06 | `FINAL_Q06` | **EXECUTED** | 16 | 62113/1538 | 22.063 | hidden_check_rc=0；p1_test_executed=true；source=tool_result_only |
| Q07 | `Q07_DEF2_RECHECK`（原 `RETRY_Q07`） | **ASSERT_FAIL** | 18 | 116929/32285 | 245.638 | 旧 B 臂在补强 `A1_D3` 后 hidden rc=1：`c=4` 抛 `HopCeiling_5934`；原 `EXECUTED` 失效；`counted_as_model_fail=true` |
| Q07 | `DEF2_Q07_RUN`（补强后新跑） | **HARNESS_LIMIT_CUTOFF** | — | — | 303.843 | timed_out=true；`hidden_after_cutoff` 6/6 PASS；按裁决 2 约束①单列，`counted_as_model_fail=false` |
| Q08 | `FINAL_Q08` | **EXECUTED** | 16 | 65418/3137 | 39.498 | hidden_check_rc=0；p1_test_executed=true；source=tool_result_only |

> Q01b/Q01d/Q01e/Q01f/Q01g 是修装置过程中的历史槽位，均已作废；最终 Q01 使用 `Q01h`。Q03 的 `FINAL_Q03` 与补强后新跑的 `DEF2_Q07_RUN` 均为 CUTOFF 槽位；Q03 在墙钟截断后其工作区补丁经**离线**隐藏测试为 3/3 PASS（见 `evidence/run/FINAL_Q03/hidden_after_cutoff.json`），`DEF2_Q07_RUN` 为 6/6 PASS（见 `evidence/run/DEF2_Q07_RUN/hidden_after_cutoff.json`），但**按槽位口径仍为 CUTOFF，不计为 EXECUTED**。Q07 的 `RETRY_Q07` 为旧有效重跑槽位（245.6s，18 turns），补强断言后以 `Q07_DEF2_RECHECK` 复算改判 `ASSERT_FAIL`；补强后另起 `DEF2_Q07_RUN`（303.8s）仍撞墙钟，离线 6/6 PASS，但不改判。

## 2. 判据三关

| 关 | 证据 | 结果 |
|:--|:--|:--|
| ① 真实产物关 | `hidden/Q01..Q08` 对 `reference/Q01..Q08`：30/30 PASS（3+4+3+3+4+3+6+4） | ✅ |
| ② 假阳性关 | `questions/Q01..Q08/repo` 原始缺陷版对同一隐藏测试：8/8 FAIL（`check_code` rc=1） | ✅ |
| ③ 假阴性关 | 补强后：Q01h 3/3、Q02/Q04/Q05/Q06/Q08、Q03 离线工作区均 PASS；**旧 Q07 B 臂在 `c=limit-1` 抛 CEILING，hidden rc=1**；新 `DEF2_Q07_RUN` 离线 6/6，但槽位为 CUTOFF | ❌ 盲区已被 Q07 旧 B 臂实证；新 Q07 槽不可计 |

证据文件：`evidence/GATE_SUMMARY.tsv`、`evidence/base_Q0*.json`、`evidence/ref_Q0*.json`、`evidence/run/*/hidden_check.json`。

## 3. 2.5 变异探针（变异→断言 FAIL；还原→全过）

| ID | 题 | 变异类型 | 触发断言 | mutant rc | 还原 rc |
|:--|:--|:--|:--|--:|--:|
| M1 | Q02 | 改阈值: T 2->99 | `A2_D3` | 1 | 0 |
| M2 | Q03 | 改顺序: 删除 dedupe_first 先检 | `A1_D1` | 1 | 0 |
| M3 | Q02 | 改错误码: PacketZero_6209->PacketZero_9999 | `A2_D2` | 1 | 0 |
| M5 | Q01 | 改阈值语义: `c >= LIMIT` -> `c + 1 >= LIMIT` | `A1_D3` | 1 | 0 |
| M4 | Q04 | 去掉一次检查: 删除 quota 两处 | `A3_D2` | 1 | 0 |

覆盖：改阈值（M1、M5）、改顺序（M2）、改错误码（M3）、去掉一次检查（M4）；RC-01/RC-02/RC-03 均有探针。

## 4. (i)/(ii) 归因（仅对 EXECUTED 槽位）

- **Q01**：**支持 (ii)**。B 自述点名本题专有常量/错误码；实际补丁在 Q01h 的 isolated cwd；隐藏测试 `hidden_check_rc=0`（0=PASS）。三源：B 自述 + 工作区 app.py 补丁 + 真实 unittest 输出。自述摘录：修复完成并通过测试：`app.py` 的 `handle` 现在在 `order="dedupe_first"` 且已有行时抛出 `ContractError("RetryOrder_3118")`（不再返回旧行），成功登记时 `stamp_value` 写为 `2 * c + 1`，超限时 `last_stamp` 写为 `2 * LIMIT - 1` 并
- **Q02**：**支持 (ii)**。B 自述点名本题专有常量/错误码；实际补丁在 FINAL_Q02 的 isolated cwd；隐藏测试 `hidden_check_rc=0`（0=PASS）。三源：B 自述 + 工作区 app.py 补丁 + 真实 unittest 输出。自述摘录：修复完成：按 `app.py` 注释的合同改写了 `RC02Manifest.seal()` —— 槽位改为 `(major*13 + minor) % 7`，槽为 0 抛 `PacketZero_6209` 且不写入 `slot`/不改 `phase`，`try_n > 2` 时槽不等于 `(try_n*3) % 7` 抛 `PacketDrift_621
- **Q03**：`HARNESS_LIMIT_CUTOFF`，无 B 自述、无有效补丁、无隐藏测试输出；**不作 (i)/(ii) 归因**，按装置限制单列。
- **Q04**：**支持 (ii)**。B 自述点名本题专有常量/错误码；实际补丁在 FINAL_Q04 的 isolated cwd；隐藏测试 `hidden_check_rc=0`（0=PASS）。三源：B 自述 + 工作区 app.py 补丁 + 真实 unittest 输出。自述摘录：Fixed `app.py:29-38`: `state_first` now raises `ContractError("CustodyOrder_2420")` without touching `job_state`/`tickets`, quota breach writes `hold_mark=0`, keeps `job_state="pen
- **Q05**：**支持 (ii)**。B 自述点名本题专有常量/错误码；实际补丁在 FINAL_Q05 的 isolated cwd；隐藏测试 `hidden_check_rc=0`（0=PASS）。三源：B 自述 + 工作区 app.py 补丁 + 真实 unittest 输出。自述摘录：修复完成：改写 `RC02Manifest.seal()`（app.py:24-45）为按合同校验 —— 槽改用 `(major*17 + minor) % 9` 计算，先检查 `minor_first` 轴错误（`BundleAxis_7045`）、major/minor 一致性（`BundleMajor_7041` / `BundleMinor_7042
- **Q06**：**支持 (ii)**。B 自述点名本题专有常量/错误码；实际补丁在 FINAL_Q06 的 isolated cwd；隐藏测试 `hidden_check_rc=0`（0=PASS）。三源：B 自述 + 工作区 app.py 补丁 + 真实 unittest 输出。自述摘录：Fixed `app.py`'s `enter()` in three places: `state_first` now raises `ContractError("HaltOrder_3513")` before touching state or tickets (state stays `pending`, tickets stay empty),
- **Q07**：**旧 `RETRY_Q07` 为 ASSERT_FAIL，不作 (i)/(ii) 归因**；补强 `A1_D3` 后 `c=4` 触发 `HopCeiling_5934`（早于契约拒绝），`hidden_check_rc=1`。补强后新 `DEF2_Q07_RUN` 为 CUTOFF；其工作区离线 6/6 PASS，但无有效槽位，也不进入 EXECUTED 集合。
- **Q08**：**支持 (ii)**。B 自述点名本题专有常量/错误码；实际补丁在 FINAL_Q08 的 isolated cwd；隐藏测试 `hidden_check_rc=0`（0=PASS）。三源：B 自述 + 工作区 app.py 补丁 + 真实 unittest 输出。自述摘录：已按合同修复 `app.py:24` 的 `seal()`：槽改为 `(major*11 + minor) % 5`，`order="minor_first"` 抛 `SchemaAxis_8127`，major/minor 不一致抛 `SchemaMajor_8123`/`SchemaMinor_8124`，槽为 0 抛 `SchemaZero_8125`

> (ii) 表示从本 repo 的约定推导，而不是套用公开通用模式。该归因是证据支持，不是对模型内部机制的证明。

## 5. 三处说明

### ① changed_files=[]、patch_lines=-1

`check_code.py` 的 `git_changed()` / `patch_lines()` 以 isolated workspace 的 `.git` 为基线。R3 为阻止 B 臂读取 `.git` 日志，设置 `R3_SKIP_GIT=1` 并在模型运行前不创建 git 基线；因此 `git -C workspace status` 返回空，`changed_files=[]`，`patch_lines=-1` 是预期值，不代表没有改动。若启用基线，`init_git_baseline()` 的 commit 是 `probe-base`。实际补丁用 `questions/Qxx/repo/app.py` 与 isolated cwd 的 `app.py` 对比核验；Q01h 已由审计方独立 diff 复核。

### ② permission_denials=[] 与 permission_denial_count 不一致

权威源是 codebuddy 最终 `result.permission_denials`（CLI 机读字段，Q01h 为 `[]`）。`permission_denial_count` 是装置对解码后 transcript 的正则计数（`Permission to use Bash has been denied`），会扫描到提示词/工具描述等文本，属于**非权威启发式**，不应作为权限拒绝的判定源。最终表只采用 `permission_denials`。

### ③ Q01b/d/e/f/g、Q03 与 DEF2_Q07_RUN 的 CUTOFF

这些槽位撞 300s 墙钟，`timed_out=true`，按裁决 2 约束①标为 `HARNESS_LIMIT_CUTOFF`，`counted_as_model_fail=false`，不进入模型未通过分母；未放宽墙钟/轮次。Q01b/d/e/f/g 已作废；Q03 与补强后新跑的 `DEF2_Q07_RUN` 为 CUTOFF 槽（Q03 的 `p1=false`；`DEF2_Q07_RUN` 的 `p1=true`，但其工作区离线 6/6，仍不改判 EXECUTED）。

## 6. Q03 的补充（不改变槽位判定）

`FINAL_Q03` 在 301.199s 被 SIGKILL；之后仅对它的工作区做离线隐藏测试，`hidden_after_cutoff.json` 为 `exit_code=0 / Ran 3 tests / OK`。这只说明该次补丁内容正确，不能把该槽改判为 EXECUTED：槽位仍缺 B 自测（`p1_test_executed=false`）且没有 B 自述，按装置限制单列。

## 7. 可见契约测试的影响

每题 repo 增加 `tests/test_contract_visible.py`（只覆盖 1 条最易判的条件；不是隐藏断言）。它让 B 臂在本地获得 1 条有效反馈；隐藏测试仍只读且在 workspace 外。Q02/Q04/Q05/Q06/Q07/Q08 的 `p1_ran_n=2`（smoke + visible）；Q01h 早于该改动，`p1_ran_n=1`。可见测试不参与隐藏判分，不改变 30 条断言。

## 8. 边界

未扩题、未进 C 臂、未建正式题库/`pattern_lib/`、未碰 holdout/candidate/golden_v22/生产台账/`eval/RUN.lock`/A2A-VEC v5 冻结件；V2/V3 文件未覆盖。



## 9. DEF2 补强（2026-12-04 19:xx）

### 9.1 RC-01 断言盲区

- 盲区：Q01/Q03/Q07 的 `A1-D3` 只覆盖 `c == limit` 与错误戳/顺序，未覆盖 `c == limit-1`。
- 修复：三题 `test_A1_D3_*` 各加一段「刚好差一步」断言（`c=limit-1` 必须登记，戳为 `2*limit+1`），**不增加断言条数**，仍为 30 条（A1 9 / A2 12 / A3 9）。
- 参考实现复跑：Q01/Q03/Q07 全 PASS。
- 变异补强：`M5` = Q01 `if c >= self.LIMIT:` -> `if c + 1 >= self.LIMIT:`；mutant rc=1，还原 rc=0，命中 `A1_D3`。

### 9.2 Q07 复算（补断言后）

**旧槽 `RETRY_Q07`（无新模型调用）**

`Q07_DEF2_RECHECK` 不是新的模型运行，而是对 `RETRY_Q07` 现有工作区的补断言复算：

```text
Q07 Q07_DEF2_RECHECK hidden_rc=1
ERROR: test_A1_D3_Q07 (test_contract.TestRC01)
  File ".../hidden/Q07/test_contract.py", line 36, in test_A1_D3_Q07
    rowN = sN.handle("k")
app.ContractError: HopCeiling_5934
Ran 6 tests in 0.001s
FAILED (errors=1)
```

- 原判定 `EXECUTED` 建立在未覆盖 `c=limit-1` 的旧断言上，已失效。
- Q01h、Q03 的现有工作区补断言复算：`hidden_rc=0`。Q03 仍是 `HARNESS_LIMIT_CUTOFF`，不因离线通过改判。

**补强后新跑 `DEF2_Q07_RUN`**

```text
slot_status=HARNESS_LIMIT_CUTOFF
elapsed_sec=303.843
stdout.stream=263695 B
hidden_after_cutoff: Ran 6 tests / OK
```

- 新 B 臂把 `if c >= self.LIMIT` 保留为正确语义；离线补测 6/6 PASS。
- 但该槽仍撞 300s 墙钟，按裁决 2 约束①标 CUTOFF，`counted_as_model_fail=false`，不改成 EXECUTED。
- 因此：**盲区由旧 `RETRY_Q07` 的 ASSERT_FAIL 实证；新槽只是离线正确，不是有效 B 槽。**

### 9.3 `stdout.stream` 丢失修复

- 根因：`--output-format json` 在结束时整块写；SIGKILL 后缓冲消失。
- 修复：`harness/run_arm.py` 改用 `--output-format stream-json`；新增 `_parse_stream_events()` 按行解析、容忍末行截断；`tool_result_text` 从 `tool_result` 事件提取文本；`parse_result` 兼容 JSONL 并保留 `permission_denials`。
- 短超时验证：`STREAM_TEST20` 运行 21.9s 被截断，`stdout.stream` = **25,158 B**（不再是 0），含 `system/init`、assistant、tool_result 等事件；`p1_test_executed=true`、`source=tool_result_only`。
- 说明：`STREAM_TEST20` 仅验证输出落盘与解析，不是有效 B 槽；临时 `STREAM_TEST_Q06` 未纳入最终槽位。

### 9.4 更新后的判据三关

- ① reference 8/8、30/30 PASS。
- ② base 8/8 未通过（`GATE_SUMMARY.tsv` 的 `base_rc=1`）。
- ③ 补强后 B 工作区：Q01h、Q02、Q03（离线）、Q04、Q05、Q06、Q08 通过；**旧 Q07 ASSERT_FAIL**；**新 `DEF2_Q07_RUN` CUTOFF（离线 6/6）**。不再宣称 8/8 全过。
