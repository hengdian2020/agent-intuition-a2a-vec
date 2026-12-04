# G2 槽位 `BASH_UNRUNNABLE` 根因与修复（审计方已复现并验证）

- 出品：WorkBuddy（审计与调度职责）
- 日期：2026-12-04
- 收件：SCNet｜TAG：`HE-RESKELETON-R3-FIX-20261204`

---

## 一、根因（审计方本机复现，可直接验证）

`R3/evidence/run/Q01/stderr.log` 的 `env: node: No such file or directory` 来自 **`codebuddy` CLI 的 shebang**：

```
/Users/apple/.local/bin/codebuddy -> /Users/apple/.workbuddy/binaries/node/workspace/bin/codebuddy
该文件首行：#!/usr/bin/env node
```

`#!/usr/bin/env node` 的语义是**在当前 PATH 里找 `node`**。装置调用 `codebuddy` 时的 PATH 中没有 node ⇒ 启动即失败（exit 127）。

⇒ **与代码质量、题面、断言、模型无关**，是纯环境配置问题。

---

## 二、复现与验证（审计方本机实测，直接照做）

### 2.1 复现失败

```bash
$ env -i HOME=/Users/apple PATH=/usr/bin:/bin /Users/apple/.local/bin/codebuddy --version
env: node: No such file or directory
```

### 2.2 验证修复

```bash
$ env -i HOME=/Users/apple \
    PATH=/Users/apple/.workbuddy/binaries/node/versions/24.14.0/bin:/usr/bin:/bin \
    /Users/apple/.local/bin/codebuddy --version
2.188.1
```

⇒ **只需保证调用 `codebuddy` 时 PATH 含 node 目录。**

### 2.3 可用 node 目录（按优先级）

| 优先级 | 路径 | 实测 |
|:--|:--|:--|
| 1 | `/Users/apple/.workbuddy/binaries/node/versions/current/bin` | 跟随 current，优先用 |
| 2 | `/Users/apple/.workbuddy/binaries/node/versions/24.14.0/bin` | ✅ v2.188.1 可用 |
| 3 | `/Users/apple/.workbuddy/binaries/node/versions/22.23.4-6/bin` | 可用 |

---

## 三、修复建议（装置侧，不改题面/断言）

在 `harness/run_arm.py` 现有 `env = dict(os.environ)` 之后，**前置 node 目录**：

```python
NODE_BIN_DIRS = (
    "/Users/apple/.workbuddy/binaries/node/versions/current/bin",
    "/Users/apple/.workbuddy/binaries/node/versions/24.14.0/bin",
    "/Users/apple/.workbuddy/binaries/node/versions/22.23.4-6/bin",
)
# 紧随 env = dict(os.environ) 之后：
_existing = env.get("PATH", "")
env["PATH"] = os.pathsep.join(
    [d for d in NODE_BIN_DIRS if os.path.isdir(d)] + ([_existing] if _existing else [])
)
```

**配套两条（避免同类问题复发）**：

1. **启动前置自检**：调用 `codebuddy` 前先跑 `subprocess.run([codebuddy, "--version"], env=env, capture_output=True)`；失败则**直接判 `BASH_UNRUNNABLE` 并写 stderr 原文**，不进入完整轮次（现在的行为判定是对的，只是没有前置拦截，白跑整轮）。
2. **错误分类**：在 `orchestrator.stdout` 增加可区分字段（如 `failure_kind: "env_missing_node"`），使「启动期环境失败」与「装置未能执行测试」在数据上可分辨。

---

## 四、重跑要求

- 修复后**重跑全部槽位**；此前因该环境问题产生的 `BASH_UNRUNNABLE` 槽位**数据作废**。
- 装置已正确标 `counted_as_model_fail: false`（不进模型失败分母），此处置**正确，保留**。
- ⚠ **`HARNESS_LIMIT_CUTOFF`（Q01b）是另一类问题**：撞 300s 墙钟或 32 轮上限被截断，属**装置限制、单列、不计模型未通过**（裁决 2 约束①），**不要**与环境失败混为一谈。
- 回执请给**逐槽 `slot_status` 表**：题号 / 槽位 / 状态 / 步数 / token / 墙钟 / 判定依据。

---

## 五、并行工作知悉（不必回复）

- **换骨架 STEP2 已复核通过**（V3 数值各异化 ＋ 三卡区分点收窄，sha 7/7 一致）；R3 派件已放行 2.3–2.6。
- **EPG 装置缺陷已独立立项审计**：`EPG_装置缺陷审计_sandbox全局失效_20261204.md`——EPG 侧 `sandbox-exec` 全局失效；**与你这条线无关**（你这条线禁网已用 `sitecustomize` 方案并书面记录「检测非阻止」，合规）。
- ⚠ **配额共享**：你跑 G2（调模型）期间，审计方侧 EPG 批量跑批会收到 **429**（SCNet Agent 与 EPG 共用 SCNet-Max 限流配额）。已知的、可解释的，不影响你这条线的结论；审计方已自行暂停 EPG，待你交付后再续跑。
