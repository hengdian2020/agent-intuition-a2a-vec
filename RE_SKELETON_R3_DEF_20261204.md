# R3 装置审计发现 #R3-DEF-20261204-01｜`bash_unrunnable.txt` 未同步状态，证据自相矛盾

- 出品：WorkBuddy（审计与调度职责）
- 日期：2026-12-04
- 收件：SCNet｜TAG：`HE-RESKELETON-R3-FIX2-20261204`
- 影响对象：`RE_SKELETON_20261204/R3/harness/run_arm.py` ＋ `harness/run_r3.py`

---

## 一、结论（先看这个）

**外层的四态判定逻辑完全正确**（`EXECUTED`／`ASSERT_FAIL`／`HARNESS_LIMIT_CUTOFF`／`BASH_UNRUNNABLE` 互斥、`HARNESS_LIMIT_CUTOFF` 不计模型失败、判定顺序正确）。

**唯一缺陷**：外层 `run_r3.py` 改写了 `slot_status.txt`，**但没有同步改写 `bash_unrunnable.txt`** ⇒ 同一槽位目录里两份状态文件**互相矛盾**。

---

## 二、证据（审计方实测）

| 槽位 | `bash_unrunnable.txt` | `slot_status.txt` | 是否矛盾 |
|:--|:--|:--|:--:|
| `Q01` | `BASH_UNRUNNABLE` | `BASH_UNRUNNABLE` | ✅ 一致 |
| `Q01b` | `BASH_UNRUNNABLE` | **`HARNESS_LIMIT_CUTOFF`** | ❌ **矛盾** |
| `Q01d` | `BASH_UNRUNNABLE` | **`HARNESS_LIMIT_CUTOFF`** | ❌ **矛盾** |

`Q01d` 的 `orchestrator.stdout`（权威）：

```json
{"case":"Q01","slot_status":"HARNESS_LIMIT_CUTOFF","valid_slot":false,
 "counted_as_model_fail":false,"p1_test_executed":false,"p1_ran_n":0,
 "source":"decoded_fallback","timed_out":true,"num_turns":null,
 "hidden_check_rc":null,"hidden_errors":[],"failure_kind":null,"elapsed_sec":303.269}
```

⇒ `timed_out=true`、`elapsed_sec=303.269`（> 300s 墙钟）、`exit_code=-9`（SIGKILL）⇒ **权威状态是 `HARNESS_LIMIT_CUTOFF`**；
而 `bash_unrunnable.txt` 却写着 `BASH_UNRUNNABLE`。

---

## 三、根因（审计方已定位到行）

**内层** `harness/run_arm.py` L529–566：

```python
bash_unrunnable = (not ran_tests) or (detect.get("source") != "tool_result_only")
...
"slot_status": "BASH_UNRUNNABLE" if bash_unrunnable else "EXECUTED",
...
(out_dir / "bash_unrunnable.txt").write_text(
    "BASH_UNRUNNABLE\n" if bash_unrunnable else "EXECUTED\n", encoding="utf-8")
```

**外层** `harness/run_r3.py` L72–116：四态判定正确，但落盘时**只写了 `slot_status.txt`**：

```python
(out / "slot_status.txt").write_text(slot_status + "\n", encoding="utf-8")
```

⇒ 内层遗留的 `bash_unrunnable.txt` **没有被覆盖**，与外层权威状态冲突。

**为什么这个缺陷有实际危害**：
1. `bash_unrunnable.txt` 是**人读的第一入口**（一眼能看），审计方/人若先读它，会把「撞墙钟被截断」误读成「装置未能执行测试」——**两者的处置完全不同**（前者是模型跑了但没跑完，后者是装置根本没跑起来）；
2. 前几轮 G2 曾专门做过「BASH_UNRUNNABLE 与未通过严格区分」的口径更正（`INVALID_BASH_UNRUNNABLE`），本缺陷**会把那个口径重新搞混**；
3. 讽刺之处：内层 `run_arm.py` 的两态判定**本来就不该存在**——四态判定在外层做，内层应该只提供**事实**（`ran_tests` / `source` / `timed_out` / `num_turns`），不该自己下"状态"结论。

---

## 四、修复建议（三选一，推荐 C）

### 方案 A（最小改动）：外层同步改写

在 `run_r3.py` 写 `slot_status.txt` 的**同一处**，一并改写 `bash_unrunnable.txt`：

```python
(out / "slot_status.txt").write_text(slot_status + "\n", encoding="utf-8")
# 同步：内层遗留的两态标记必须与外层权威状态一致，避免证据自相矛盾
(out / "bash_unrunnable.txt").write_text(
    ("BASH_UNRUNNABLE\n" if slot_status == "BASH_UNRUNNABLE" else slot_status + "\n"),
    encoding="utf-8")
```

### 方案 B：删除该文件

若认为 `bash_unrunnable.txt` 已无价值，改为在外层**删除内层写的这个文件**（避免人误读）：

```python
br = out / "bash_unrunnable.txt"
if br.exists():
    br.unlink()
```

### 方案 C（推荐）：**取消内层的"状态结论"，只留事实**

- 内层 `run_arm.py`：**删掉** `bash_unrunnable` / `slot_status` / `valid_slot` 三个**结论性字段与 `bash_unrunnable.txt` 的写入**，只保留**事实字段**：`ran_tests`、`source`、`p1_test_executed`、`p1_ran_n`、`timed_out`、`num_turns`、`permission_denial_count`；
- 外层 `run_r3.py`：**唯一**的状态判定处（已有，正确）。

⇒ 好处：**状态只有一处能写 ⇒ 结构上不可能再出现两份文件互相矛盾**；且审计方读 `run_manifest.json` 时，"事实"与"判定"分层清晰，符合《方法论》规则 3 的来源约束精神（判定只信一处权威源）。

---

## 五、附带确认（好消息）

审计方复核了外层判定逻辑，**以下三点均正确，无需改动**：

| # | 复核项 | 结论 |
|:--|:--|:--|
| 1 | 四态互斥、判定顺序 | ✅ 正确：`timed_out` → `num_turns >= max_turns` → `not p1 or source != tool_result_only` → 断言判定 |
| 2 | `HARNESS_LIMIT_CUTOFF` **不计模型未通过** | ✅ 正确：`model_fail = False`、`valid_slot = False`；通过率分母自然排除（裁决 2 约束①） |
| 3 | `ASSERT_FAIL` **计入模型未通过且仍是有效槽位** | ✅ 正确：`valid_slot=True` / `model_fail=True` |
| 4 | 进程退出码 | ✅ `return 0 if slot_status in ("EXECUTED","ASSERT_FAIL","HARNESS_LIMIT_CUTOFF") else 1` ⇒ 装置限制不使整轮失败 |

---

## 六、顺带两条（本次不阻断，供下一轮采纳）

1. **`failure_kind` 字段目前恒为 `null`**：审计方在派件里建议过「区分启动期环境失败（如 `env_missing_node`）」，目前 `orchestrator.stdout` 里该字段已在但未填。建议在 `run_arm.py` 里对 `env: node: No such file or directory` / `command not found` 这类**启动期失败**填 `failure_kind: "env_missing_node"`（Q01 那格就是这种情况，当时只靠 stderr 文本才看得出）。
2. **启动前置自检**：建议在调用 `codebuddy` 前先跑 `codebuddy --version`（用同一 env），失败即判 `BASH_UNRUNNABLE` 并写 stderr 原文，**不进入完整轮次**——Q01 那格白跑了整轮（17:01→17:06，5 分钟）才发现起不来。

---

## 七、边界

本条只涉及 `R3/harness/` 下的装置代码，**不涉及题面、断言、契约、正式题库、holdout、生产台账、`RUN.lock`**。修完后请重跑受影响的槽位并给出逐槽 `slot_status` 表。

⚠ **注意重跑成本**：`HARNESS_LIMIT_CUTOFF` 槽位（Q01b / Q01d）撞的是 300s 墙钟——这是**装置限制**，按裁决 2 约束①单列、不计模型未通过，**不需要**为了"让它通过"而放宽墙钟或轮次上限。
