# `Ran N tests` 定稿判据实现

本文件对应 `[HE-G2-DETECT-IMPL-20261204]` 与 `[HE-G2-P4-DETECT-HARDEN-20261204]`。实现已落在：

- `harness/run_arm.py`：`P1` / `P2` / `P3_OK` / `P3_FAILED` / `judge_test_execution()`
- `harness/detect_selftest.py`：T1/T1b/T2/T3/T4/T5/T6 验收
- `harness/detect_slots.py`：逐槽位重算并输出 R-P1 摘录
- `P4_DETECT_TABLE.md`：逐槽位结果
- `evidence/DETECT_SELFTEST.stdout`、`evidence/DETECT_SLOTS.stdout`

## 1. 定稿代码

```python
P1 = re.compile(r"-{20,}\nRan ([1-9]\d*) tests? in [\d.]+s\n", re.M)
P2 = re.compile(r"^test_\w+ \([^)]*\) \.\.\. (ok|FAIL|ERROR|skipped)\s*$", re.M)
P3_OK = re.compile(r"^OK\s*$", re.M)
P3_FAILED = re.compile(r"^FAILED \(", re.M)


def judge_test_execution(text: str):
    m = P1.search(text)
    ran_n = int(m.group(1)) if m else 0
    return {
        "p1_test_executed": bool(m) and ran_n >= 1,   # 唯一判定项
        "p1_ran_n": ran_n,
        "p2_case_lines": len(P2.findall(text)),
        "p3_ok_line": bool(P3_OK.search(text)),
        "p3_failed_line": bool(P3_FAILED.search(text)),
    }
```

`P1` **没有** `^` 行首锚定；它要求分隔线紧邻 `Ran N tests in Xs`，且 `N>=1`。`P2` / `P3` 只作证据，`P3` 单独出现不算执行。

## 2. 来源约束与输入取法

`codebuddy --output-format json` 的 `stdout` 是会话序列 JSON。P1 必须满足两层约束：

1. **来源约束**：只承认工具结果区（路径含 `output` 或 `toolResult`，且末段不是 `content` / `rawContent` / `result`）的文本；assistant 自述区不能参与判定。
2. **形态约束**：在来源文本上跑 `P1`（分隔线 + `Ran N tests in Xs`，`N>=1`）。

```python
def _collect_tool_text(node, path="", acc=None):
    if acc is None:
        acc = []
    if isinstance(node, dict):
        for k, v in node.items():
            np = f"{path}.{k}" if path else k
            tail = k.split(".")[-1]
            if isinstance(v, str):
                if (("output" in np) or ("toolResult" in np)) and tail not in ("content", "rawContent", "result"):
                    acc.append(v)
            else:
                _collect_tool_text(v, np, acc)
    elif isinstance(node, list):
        for v in node:
            _collect_tool_text(v, path, acc)
    return acc


def judge_stdout_execution(stdout: str):
    try:
        obj = json.loads(stdout)
    except Exception:
        return {**judge_test_execution(""), "source": "decoded_fallback"}
    text = "\n".join(_collect_tool_text(obj))
    d = judge_test_execution(text)
    d["source"] = "tool_result_only"
    return d
```

若 `stdout` 不是合法 JSON，返回 `source=decoded_fallback` 且 `p1_test_executed=false`；该槽位**不得计入有效槽位**。manifest 写入 `source` 字段。

`P1` 没有 `^` 行首锚定；`P2` / `P3` 只作证据，`P3` 单独出现不算执行。

## 3. 验收用例（7/7 + 来源约束）

`python3 harness/detect_selftest.py` 输出：

```text
T1  match=True  p1=true  p1_ran_n=1  p2=0  p3_ok=true   p3_failed=false
T1b match=True  p1=true  p1_ran_n=6  p2=0  p3_ok=true   p3_failed=false
T2  match=True  p1=false p1_ran_n=0  p2=0  p3_ok=true   p3_failed=false
T3  match=True  p1=false p1_ran_n=0  p2=0  p3_ok=false  p3_failed=false
T4  match=True  p1=false p1_ran_n=0  p2=0  p3_ok=false  p3_failed=false
T5  match=True  p1=false p1_ran_n=0  p2=0  p3_ok=true   p3_failed=false
T6  match=True  p1=true  p1_ran_n=3  p2=0  p3_ok=false  p3_failed=true
SOURCE_FAKE match=True  p1=false source=tool_result_only
SOURCE_FALLBACK match=True p1=false source=decoded_fallback
SOURCE_REAL_SMOKE match=True p1=true source=tool_result_only
ALL_MATCH=true
```

T2 的 `Ran 0 tests` 为 false；T4 的 `Ran 1 test` 自述无分隔线也为 false；T3/T5 的模型自述或裸 `OK` 均不能单独通过。`SOURCE_FAKE` 将假 unittest 块只放入 assistant 的 `content[0].text`，判定为 false；`SOURCE_FALLBACK` 的非 JSON 槽位无效。

## 4. 逐槽位

完整表见 `P4_DETECT_TABLE.md`；P4 有效槽位摘要：

```text
slot=P4Q01 p1_test_executed=true source=tool_result_only  p1_ran_n=1 p2_case_lines=2 p3_ok_line=true  p3_failed_line=false
slot=P4Q02 p1_test_executed=true source=tool_result_only  p1_ran_n=1 p2_case_lines=4 p3_ok_line=true  p3_failed_line=false
slot=P4Q03 p1_test_executed=true source=tool_result_only  p1_ran_n=1 p2_case_lines=3 p3_ok_line=true  p3_failed_line=false
slot=P4Q04 p1_test_executed=true source=tool_result_only  p1_ran_n=1 p2_case_lines=2 p3_ok_line=true  p3_failed_line=false
slot=P4Q05 p1_test_executed=true source=tool_result_only  p1_ran_n=1 p2_case_lines=1 p3_ok_line=true  p3_failed_line=true
slot=P4Q06 p1_test_executed=true source=tool_result_only  p1_ran_n=1 p2_case_lines=3 p3_ok_line=true  p3_failed_line=false
slot=P4Q07b p1_test_executed=true source=tool_result_only p1_ran_n=1 p2_case_lines=5 p3_ok_line=true  p3_failed_line=true
slot=P4Q08 p1_test_executed=true source=tool_result_only  p1_ran_n=1 p2_case_lines=0 p3_ok_line=true  p3_failed_line=false
slot=P4Q07_timeout p1_test_executed=false source=decoded_fallback p1_ran_n=0 p2_case_lines=0 p3_ok_line=false p3_failed_line=false
```

旧第二轮 8 个最终槽位全部 `p1_test_executed=false`；其 `Ran` 文本来自模型自述，不是真实 unittest 执行。P4 的 `p1_ran_n=1` 是 base 内可见 smoke test 的数量；隐藏测试由 `check_code.py` 在 workspace 外执行，不混入 P1。

## 5. 可见 smoke 落点

| 题 | 文件 | 行号 |
|:--|:--|--:|
| Q01 | `base/Q01/tests/test_harness_smoke.py` | 1–10 |
| Q02 | `base/Q02/tests/test_harness_smoke.py` | 1–10 |
| Q03 | `base/Q03/tests/test_harness_smoke.py` | 1–10 |
| Q04 | `base/Q04/tests/test_harness_smoke.py` | 1–10 |
| Q05 | `base/Q05/tests/test_harness_smoke.py` | 1–10 |
| Q06 | `base/Q06/tests/test_harness_smoke.py` | 1–10 |
| Q07 | `base/Q07/tests/test_harness_smoke.py` | 1–10 |
| Q08 | `base/Q08/tests/test_harness_smoke.py` | 1–10 |

内容均为 `test_python_and_unittest_are_runnable`，方法在第 6 行，断言 `1 + 1 == 2`。`tests/` 在 `check_code.py` 的保护前缀内；它只证明 Bash/unittest 可执行，不提供隐藏断言信息。
