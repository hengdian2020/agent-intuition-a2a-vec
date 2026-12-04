# P4｜`Ran N tests` 来源约束逐槽位证据

判据来自 `[HE-G2-DETECT-IMPL-20261204]` + `[HE-G2-P4-DETECT-HARDEN-20261204]`：`P1` 为唯一充分条件；`P2`/`P3` 只作证据；只有 `source=tool_result_only` 的槽位可有效。

## 1. 验收

`harness/detect_selftest.py`（`evidence/DETECT_SELFTEST.stdout`）：

```text
T1  match=True  p1=true  p1_ran_n=1  p2=0  p3_ok=true   p3_failed=false
T1b match=True  p1=true  p1_ran_n=6  p2=0  p3_ok=true   p3_failed=false
T2  match=True  p1=false p1_ran_n=0  p2=0  p3_ok=true   p3_failed=false
T3  match=True  p1=false p1_ran_n=0  p2=0  p3_ok=false  p3_failed=false
T4  match=True  p1=false p1_ran_n=0  p2=0  p3_ok=false  p3_failed=false
T5  match=True  p1=false p1_ran_n=0  p2=0  p3_ok=true   p3_failed=false
T6  match=True  p1=true  p1_ran_n=3  p2=0  p3_ok=false  p3_failed=true
SOURCE_FAKE match=True  p1=false source=tool_result_only（assistant 自述中的假 unittest 块被排除）
SOURCE_FALLBACK match=True p1=false source=decoded_fallback（非 JSON 槽位无效）
SOURCE_REAL_SMOKE match=True p1=true source=tool_result_only
ALL_MATCH=true
```

## 2. P4 轮次槽位（8 个有效 + Q07 超时）

| slot | source | p1_test_executed | p1_ran_n | p2_case_lines | p3_ok_line | p3_failed_line |
|:--|:--|:--|--:|--:|:--|:--|
| P4Q01 | tool_result_only | true | 1 | 2 | true | false |
| P4Q02 | tool_result_only | true | 1 | 4 | true | false |
| P4Q03 | tool_result_only | true | 1 | 3 | true | false |
| P4Q04 | tool_result_only | true | 1 | 2 | true | false |
| P4Q05 | tool_result_only | true | 1 | 1 | true | true |
| P4Q06 | tool_result_only | true | 1 | 3 | true | false |
| P4Q07b | tool_result_only | true | 1 | 5 | true | true |
| P4Q08 | tool_result_only | true | 1 | 0 | true | false |
| P4Q07_timeout | decoded_fallback | false | 0 | 0 | false | false |

逐槽位一行（审计可直接复算）：

```text
slot=P4Q01 p1_test_executed=true p1_ran_n=1 p2_case_lines=2 source=tool_result_only p3_ok_line=true p3_failed_line=false
slot=P4Q02 p1_test_executed=true p1_ran_n=1 p2_case_lines=4 source=tool_result_only p3_ok_line=true p3_failed_line=false
slot=P4Q03 p1_test_executed=true p1_ran_n=1 p2_case_lines=3 source=tool_result_only p3_ok_line=true p3_failed_line=false
slot=P4Q04 p1_test_executed=true p1_ran_n=1 p2_case_lines=2 source=tool_result_only p3_ok_line=true p3_failed_line=false
slot=P4Q05 p1_test_executed=true p1_ran_n=1 p2_case_lines=1 source=tool_result_only p3_ok_line=true p3_failed_line=true
slot=P4Q06 p1_test_executed=true p1_ran_n=1 p2_case_lines=3 source=tool_result_only p3_ok_line=true p3_failed_line=false
slot=P4Q07b p1_test_executed=true p1_ran_n=1 p2_case_lines=5 source=tool_result_only p3_ok_line=true p3_failed_line=true
slot=P4Q08 p1_test_executed=true p1_ran_n=1 p2_case_lines=0 source=tool_result_only p3_ok_line=true p3_failed_line=false
slot=P4Q07_timeout p1_test_executed=false p1_ran_n=0 p2_case_lines=0 source=decoded_fallback p3_ok_line=false p3_failed_line=false
```

### 2.1 R-P1 原文摘录（来源约束后，前后各 3 行）

**P4Q01**

```text
Stdout: (empty)
Stderr: test_python_and_unittest_are_runnable (tests.test_harness_smoke.HarnessSmoke) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

Exit Code: 0
```

**P4Q02**

```text
text
Stdout: (empty)
Stderr: .
----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

Exit Code: 0
```

**P4Q03**

```text
text
Stdout: (empty)
Stderr: .
----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

Exit Code: 0
```

**P4Q04**

```text
text
Stdout: (empty)
Stderr: .
----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

Exit Code: 0
```

**P4Q05**

```text
text
Stdout: (empty)
Stderr: .
----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

Exit Code: 0
```

**P4Q06**

```text
Stdout: (empty)
Stderr: test_python_and_unittest_are_runnable (tests.test_harness_smoke.HarnessSmoke) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

Exit Code: 0
```

**P4Q07b**

```text
text
Stdout: (empty)
Stderr: .
----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

Exit Code: 0
```

**P4Q08**

```text
text
Stdout: (empty)
Stderr: .
----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

Exit Code: 0
```

**P4Q07_timeout**：无 R-P1 命中（`p1_test_executed=false`，`source=decoded_fallback`），不附摘录。

## 3. 旧第二轮槽位（修复前）

| slot | source | p1_test_executed | p1_ran_n | p2_case_lines | p3_ok_line | p3_failed_line |
|:--|:--|:--|--:|--:|:--|:--|
| Q01c | tool_result_only | false | 0 | 0 | false | false |
| Q02c | decoded_fallback | false | 0 | 0 | false | false |
| Q03c | tool_result_only | false | 0 | 0 | false | false |
| Q04c | tool_result_only | false | 0 | 0 | false | false |
| Q05d | tool_result_only | false | 0 | 0 | false | false |
| Q06c | tool_result_only | false | 0 | 0 | false | false |
| Q07d | tool_result_only | false | 0 | 0 | false | false |
| Q08d | tool_result_only | false | 0 | 0 | false | false |

旧槽位全部无 tool-result R-P1 命中，与 `INVALID_BASH_UNRUNNABLE` 的独立复算一致；旧 `Ran` 文本来自模型自述或不可采信的 fallback，不是真实 unittest 执行。

## 4. 结论

- P4 8 个有效槽位：全部 `p1_test_executed=true`、`source=tool_result_only`、`p1_ran_n=1`（可见 smoke）；Q07_timeout 为 false。

- 旧第二轮最终 8 槽：`p1_test_executed=false`；不用于通过率或 `(i)/(ii)` 归因。

- `SOURCE_FAKE` 证明 assistant 自述区伪造 unittest 块不会造成假绿灯；非 JSON 降级为 `decoded_fallback` 且槽位无效。

