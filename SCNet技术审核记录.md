# SCNET 技术审核记录（对象错位 + 意外收获）

> 日期：2026-11-25
> 提交对象：`agent_sop/` 的 EPG 三个脚本（derive_metrics.py / registry_sync.py / len_match.py）
> SCNet 实际审核对象：`mva/` 的 Lean 4 闸门脚本（no_global_check.py / scan_adoption.py）
> 状态：**对象错位**，但审核结果真实且有价值（发现 mva/ 脚本 13 处 bug + 1 处回归）

---

## 一、对象错位说明

我提交的是 EPG agent 场景的三个脚本（`agent_sop/eval/validators/`），但 SCNet 审核的是 AI 数学直觉 Lean 4 场景的闸门脚本（`mva/scripts/`）。原因可能是 SCNet 把「EPG 工程骨架」与「mva 骨架」混淆（EPG 方法论来源是 v4.3.1，而 v4.3.1 对应 mva/）。

**待连接恢复后**：纠正对象，让 SCNet 重新审核 `agent_sop/` 的正确脚本。

---

## 二、SCNet 的审核结论（mva/ 脚本，真实 bug）

SCNet 做了实证测试：`make selftest`、`make no-global`、`make adoption`、`make all`、SPEC.lock 哈希校验，以及 33 个 no_global 反例夹具 + 22 个 scan_adoption 夹具。

**结论：不能判「通过」。** 三处修复的目标用例 3/3 复现，但闸门仍有 **13 处判定错误（7 漏拦 + 6 误拦）+ 1 处回归**。

### no_global_check.py（11 处）

| ID | 级别 | 类型 | 症状 | 根因 |
| :--- | :---: | :---: | :--- | :--- |
| NG-01 | P0 | 漏拦 | `@[reducible] instance` → 放行 | INSTANCE_RE 锚定 `^\s*instance`，`@[...]` 前缀使检测失效 |
| NG-02 | P0 | 漏拦 | `deriving instance` → 放行 | 没扫描 `deriving` 命令 |
| NG-03 | P1 | 漏拦 | 跨行属性块 → 失效 | splitlines 逐行扫描 |
| NG-04 | P1 | 误拦 | `attribute [-simp]` → 拦截 | `-simp`（移除属性）被当 `simp` |
| NG-05 | P1 | 误拦 | `local  simp`（双空格）→ 拦截 | lookbehind 只容一个空白 |
| NG-06 | P1 | 误拦 | 嵌套块注释 → 误拦 | 非贪婪 `/-.*?-/` 遇第一个 `-/` 就停 |
| NG-07 | P2 | 误拦 | 字符串里的 `@[simp]` → 误拦 | 不去字符串字面量 |
| NG-08 | P1 | 漏拦 | `@[coe]` → 放行 | coercion 与 instance/simp 并列但没扫描 |
| NG-09 | P1 | 环境 | 不排除 `.lake` → 扫依赖源码 | `rglob("*.lean")` 不排除 .lake |
| NG-10 | P2 | 诊断 | 行号前移 | 去块注释删了换行 |
| NG-11 | P3 | 边界 | 字符串里的 `--` 被当注释 | 不区分字符串/注释 |

### scan_adoption.py（SA-01 回归 + SA-02 漏计）

| ID | 级别 | 类型 | 症状 |
| :--- | :---: | :---: | :--- |
| SA-01 | P0 | 回归 | `open Probation.T (a b)` → 误判为无限定 open（**我引入的，已修复**） |
| SA-02 | P0 | 漏计 | `theorem bar : Probation.T.add_zero_prob` → 全空（def/theorem 声明行被跳过） |

---

## 三、核心洞察（SCNet 的一句话判断）

> **「用正则近似 Lean 语法」这件事本身有缺陷。** 单空格、命令级 local、private instance、scoped instance 都判对了，说明修复方向没错——但错在「用正则近似语法」本身。

这意味着：静态正则闸门只能作为**启发式降误报率**，不能作为**权威判定**。真正可靠的判定要落到 Lean 内核（`#print axioms`、`#eval`）层面，而非正则扫描。

---

## 四、已修复

- **SA-01 回归**（我引入）：`scan_adoption.py` 的无限定 open 检测，`([\w.]+)(?!\s*\()` 贪婪回溯把 `open NS (a b)` 误判为无限定 open。修复：加 `\s*$` 锚定行尾。已验证 4 个用例全通过。

## 五、待办

1. **纠正对象错位**：连接恢复后，让 SCNet 重新审核 `agent_sop/eval/validators/` 的 derive_metrics.py / registry_sync.py / len_match.py。
2. **mva/ 剩余 12 处 bug**（NG-01~NG-11 + SA-02）：这些是 mva/ 场景的历史遗留，与当前 EPG agent 场景无关，按优先级另行处理。
