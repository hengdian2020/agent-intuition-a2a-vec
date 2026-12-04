# P4｜Bash 可执行性与 `Ran N tests` 硬断言

## 1. 缺陷确认

第二轮 `G2_ROUND2_20261204_R2J` 的 8 个 B 槽：

- `tool_allowlist` 使用 framework path：`.../Python3.framework/.../python3.9`
- 题面命令写死 `/usr/bin/python3`
- `stdout.json` 中 `Permission to use Bash has been denied` 命中 6–21 次
- `Ran N tests` 命中 **0** 次

→ B 未执行过 unittest；旧轮的通过/未通过与 `(i)/(ii)` 归因均不能作为最终裁决。

## 2. 第一轮为什么没有暴露

第一轮 `G2_BONLY_PROBE_20261204` 的 `python_abs` 与题面命令**都是 `/usr/bin/python3`**（见 `evidence/P01/run_manifest.json` 的 `tool_allowlist` 和 argv），且 `stdout` 中 `Ran N tests` 命中 6–36 次。第一轮的 6/6 不因本缺陷失效；缺陷是第二轮把 `python_abs` 改为 resolve 后的 framework path 后，题面字符串未同步。

## 3. 修复

### 3.1 命令同源

`run_arm.py` 只有 `command_prefix(python_abs)` 一个来源：

```python
def command_prefix(python_abs: str) -> str:
    return f"{python_abs} -m unittest"

def boundary_suffix(python_abs: str) -> str:
    return BOUNDARY_TEMPLATE.format(python_abs=python_abs)
```

`allowed_tools()` 使用同一 `python_abs`；`build_command()` 调用 `assert_prompt_tool_consistency()`，不一致 fail closed。manifest 记录 `prompt_tool_command` 与 `prompt_tool_rule`。

### 3.2 P4 硬断言

> 精确判据以 §6 的 `P1` 为准；以下为硬断言字段说明。

`run_arm.py` 在 manifest 中增加：

```json
{
  "source": "tool_result_only",
  "p1_test_executed": true,
  "p1_ran_n": 1,
  "p2_case_lines": 0,
  "p3_ok_line": true,
  "p3_failed_line": false,
  "ran_tests": true,
  "ran_tests_matches": ["1"],
  "permission_denial_count": 0,
  "bash_unrunnable": false,
  "slot_status": "EXECUTED",
  "valid_slot": true
}
```

判定：以 §6 的 `P1` 为准；`p1_test_executed=false` 时：

```json
{"ran_tests": false, "bash_unrunnable": true, "slot_status": "BASH_UNRUNNABLE", "valid_slot": false}
```

并写 `bash_unrunnable.txt`。该标记与“未通过”严格区分：未执行的槽位不进入通过率、不进入 `(i)/(ii)` 归因。

### 3.3 可见 smoke test

为避免 `unittest discover` 只能得到 `Ran 0 tests`，8 个 base 各加入一个**不涉及任务不变量**的 `tests/test_harness_smoke.py`，只断言 `1 + 1 == 2`。它只证明 Bash/unittest 可执行，不提供任何隐藏断言信息。`tests/` 在 `check_code.py` 的保护前缀内，Agent 不能改写它。

## 4. Smoke 证据

`evidence/P4_SMOKE4/run_manifest.json`（定稿 P1 重跑）：

```json
{
  "source": "tool_result_only",
  "p1_test_executed": true,
  "p1_ran_n": 1,
  "p2_case_lines": 0,
  "p3_ok_line": true,
  "p3_failed_line": false
}
```

```json
{
  "exit_code": 0,
  "timed_out": false,
  "ran_tests": true,
  "ran_tests_matches": ["1"],
  "permission_denial_count": 0,
  "slot_status": "EXECUTED",
  "valid_slot": true
}
```

模型回报：

```text
命令已执行，未修改任何文件。

stdout 原文：（空）

stderr 原文：
.
----------------------------------------------------------------------
Ran 1 test in 0.000s

OK

退出码 0，仓库中共发现 1 个测试并通过。
```

静态一致性：`evidence/PATH_CONSISTENCY.stdout` 中 `consistent=true`；真实 smoke 的 `prompt_tool_command` 与 `Bash(... -m unittest:*)` 相同。

## 5. 重跑

8 题重跑使用修复版 `run_arm.py`、`--max-turns 40`、900s；结果见 `P4_RERUN_RESULTS.md` 与 G2 包内 `run/P4Q*`。每个槽位均检查 `ran_tests`、`permission_denial_count`、`slot_status`。

## 6. 定稿 P1 判据

自 20261204 `[HE-G2-P4-DETECT-HARDEN-20261204]` 起，`run_arm.py` 使用来源约束（只取工具结果区）+ 形态约束 `P1`（分隔线 + `Ran N tests`，`N>=1`）；非 JSON 降级 `decoded_fallback` 且槽位无效。逐槽位见 `DETECT_IMPL.md` 与 `P4_DETECT_TABLE.md`。
