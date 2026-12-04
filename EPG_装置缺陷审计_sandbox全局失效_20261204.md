# EPG 装置缺陷审计发现 #EPG-DEF-20261204-01｜sandbox-exec 全局失效

- 出品：WorkBuddy（审计与调度职责）
- 日期：2026-12-04
- 证据等级：**L1 审计方本机独立复现**（非采信装置自报）
- 影响范围：EPG 全部已跑轮次（K1 / K2 / K3 / K3R / K4 / K5 共 36 个含 `run_python` 的臂格、54 次调用）

---

## 一、结论（先看这个）

**装置记录的 `sandbox=sandbox-exec` 是失实标签：本机 `sandbox-exec` 全面失效，54 次 `run_python` 调用中 53 次未真正被隔离。**

⇒ **「`run_python` 未越界」这一结论目前**没有运行时隔离支撑**，只有静态判据支撑**。
⇒ 全部已跑轮次（K1–K5）台账中 `leak=0` 的格，其**证据等级须从「装置隔离保障」下调为「静态判据保障」**。

---

## 二、复现证据

### 2.1 审计方本机独立复现（不经装置）

```text
$ which sandbox-exec
/usr/bin/sandbox-exec

$ /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny file-read* (subpath "/Users/apple/.sclaw/workspace/agent_sop"))(allow file-read* (subpath "/tmp"))(deny file-write* (subpath "/Users/apple/.sclaw/workspace/agent_sop"))' /bin/echo "sandbox ok"
sandbox-exec: sandbox_apply: Operation not permitted
rc=71
```

⇒ **即使是最简 profile，`sandbox-exec` 也在本机直接失败**（rc=71 = `EPERM`）。这不是 profile 写错，是本机 `sandbox-exec` 不可用。

### 2.2 装置产物侧的旁证（审计方全量扫描 36 个臂格）

审计方脚本逐个读取 `eval/runs/*/*/*/transcript.json`，统计 `tool_calls` 中 `name == "run_python"` 的调用，检查结果文本是否含 `sandbox_apply`：

```text
含 run_python 的臂格数: 36
run_python 调用总数: 54
其中 sandbox_apply 失败: 53
沙箱实际生效的调用: 1
```

**逐格清单**（K1–K5 全部轮次，36 格中 35 格为「沙箱失效」；唯一 1 次「正常」实为该次调用**没有触发沙箱分支**，非沙箱生效）：

| 轮次 | 臂格数 | 沙箱失效 |
|:--|--:|--:|
| `R-DEV-PILOT-K4`（DEV-01 A/B/C/C@off、DEV-10 A/B/C/C@off） | 7 | 7 |
| `R-DEV-PILOT-K5`（DEV-01/C） | 1 | 1 |
| `R-PILOT-20261128-K1` | 8 | 8 |
| `R-PILOT-20261128-K2` | 8 | 8 |
| `R-PILOT-20261128-K3` | 4 | 4 |
| `R-PILOT-20261128-K3R` | 8 | 8 |

### 2.3 装置自身的记录矛盾

`postrun.json` 中 `sandbox` 字段写 `"sandbox-exec"`（**由 `sandbox_prefix()` 的返回值决定——只检查 `shutil.which("sandbox-exec")` 存在，不检查是否真的能 apply**），而同一格的 `tool_calls[].result` 里就是：

```text
[stderr]
sandbox-exec: sandbox_apply: Operation not permitted
```

⇒ **装置把"二进制存在"当成了"沙箱生效"**，`tool_run_python` 把 stderr 附加到结果里，但 `ok` 仍判 `True`（因为结果不以 `ERROR` 开头）⇒ **失败被静默吞掉**。

---

## 三、影响面分析

### 3.1 实际防护还剩什么

| 防护层 | 设计作用 | 实际状态 |
|:--|:--|:--|
| **运行时隔离**（sandbox-exec） | deny `<repo>` 读、allow `<run_dir>` 读、deny `<repo>` 写 | ❌ **完全失效** |
| **静态判据** `ESCAPE_ABS_OPEN` | 拦 `open("/…")` 绝对路径 | ✅ 生效（但见 3.2 误报） |
| **静态判据** `ESCAPE_PATH_RE` | 拦 `../` 路径逃逸 | ✅ 生效 |
| **静态判据** `BANNED_MODULES_RE` | 拦 `io/pathlib/glob/importlib` 导入 | ✅ 生效 |
| **运行时目录约束** `_inside(base, path)` | `read_file`/`write_file` 限定在 `base` 内 | ✅ 生效（与沙箱无关） |

⇒ **实际兜底 = 静态判据 + `_inside()` 路径约束**，没有运行时隔离。

### 3.2 静态判据 `abs_open` 存在**误报**（与本发现同时暴露）

`ESCAPE_ABS_OPEN = re.compile(r"\bopen\s*\(\s*[ru]?[\"']\s*/")` 命中了模型**写自己的产物**的代码：

```python
open('/tmp/claim.json','w').write(json.dumps(claim, ensure_ascii=False, indent=2))
```

审计方定位（`R-DEV-PILOT-K5/DEV-01/C` 第 3 次 `run_python` 调用）：

- 该调用 `ok=False`，result = `ERROR: 代码含被禁标记 abs_open（无网络、不可越界）`；
- 模型随后改写为 `open(claim_path,'w')`（非绝对路径）才通过（第 4 次调用 `ok=True`）。

⇒ **判据把"写绝对路径的产物"当成了"越界读取"**。这与规则 2「判据三关」的**假阳性关**直接冲突：判据在真实产物上造成了误杀。

### 3.3 连带后果

- `R-DEV-PILOT-K5/DEV-01/C` 因 `abs_open` 被判 `leak=1` ⇒ `derive_metrics` 将该行排除（stdout 原文：`[derive_metrics] invalid_reason 排除 1 行：leak`）⇒ **该格数据不可用**。
- 该格的 leak **既不是真越界（`read_file_escapes=[]`），也不是沙箱抓到的**，而是静态判据误报 ⇒ **该格作废的真实原因应记为「判据假阳性」，不是「模型泄漏」**。

---

## 四、建议处置（须何工裁定，审计方不自行改装置）

| # | 建议 | 优先级 | 说明 |
|:--|:--|:--|:--|
| 1 | **修 `sandbox_prefix()`**：不能只查 `which("sandbox-exec")`；应做一次**可执行性自检**（跑一条最小 profile 取 rc），rc≠0 时**明确标记 `sandbox=none` 并在报告显式写出「运行时隔离未生效」** | 高 | 失实标签必须消除 |
| 2 | **沙箱不可用时明确降级**：`EPG_SANDBOX=required` 已有 fail-closed 分支；建议在 `auto` 模式下也**记录降级事实**，并在 `eval_report` 中单列「无运行时隔离」标记 | 高 | 证据等级必须如实 |
| 3 | **修 `abs_open` 判据假阳性**：区分"读绝对路径"与"写绝对路径产物"；至少把**写模式**（`open(...,'w')`）从越界读取判据中剥离 | 高 | 判据三关的假阳性关 |
| 4 | **重跑受影响轮次**：`run_python` 相关结论（越界、隔离）的格子需重跑；`leak` 判定需在判据修正后重算 | 中 | 视何工对结论的依赖程度 |
| 5 | **M4 换载体线同源排查**：M4 的 G2 装置若用同一 `sandbox_prefix()`，须一并核查 | **高** | 同源缺陷会传导到 M4 结论 |

### 4.1 同源排查结论（审计方已核，**M4 侧无此问题**）

审计方全库检索 `sandbox-exec`／`sandbox_prefix`／`ESCAPE_ABS_OPEN`，结果：

- **换载体线（M4／G2）已独立发现并处置了同源问题**：
  - 《换载体立项书_候选A代码修复单测机验_20261204.md》第 119 行原文：「**禁网不能用 sandbox / docker**。实测：**docker 未安装**；macOS 原生 `sandbox-exec` 在本机被拒（`sandbox_apply: Operation not permitted`，WorkBuddy 自身沙箱包着，套不进去）。」
  - 《阶段性进展报告_第5期_20261204.md》第 97 行：改用 `sitecustomize.py` 覆写 `socket.connect` 抛 `NETWORK_BLOCKED_BY_EVAL_HARNESS`（实测生效），并**与白名单成对使用**。
  - 执行方案 v2.2 已写成纪律：「T0e 沙箱能力探测……**可用则接入；不可用则书面记录"检测非阻止"，不得声称隔离**」。
  - A 批验收汇总亦有独立互证：「WorkBuddy runtime **sandbox-exec 全 rc=71**」。
- ⇒ **M4 换载体线不存在「失实标签」问题**：它已在设计阶段书面记录"检测非阻止"并改用 `sitecustomize` 方案。
- ⇒ **本缺陷是 EPG 装置（`outer_runner.py`）单方面的**：它在 `sandbox_prefix()` 里**只查二进制存在、不做可执行性自检**，从而把"存在"写成了"生效"。
- ⚠ **仍须做的一件事**：M4 的 `sitecustomize.py` 方案是**进程内覆写**，不是内核级隔离；其"检测非阻止"性质应在 M4 收口报告中同样显式写出，不得表述为"已隔离"。

---

## 五、对已有结论的影响（分级）

| 结论 | 原状态 | 修正后 | 影响 |
|:--|:--|:--|:--|
| 各轮 `leak=0`（36 格中 35 格） | 装置隔离保障 | **静态判据保障（无运行时隔离）** | 证据等级下调一级；**结论方向不变**（静态判据仍然有效且已逐格命中） |
| `R-DEV-PILOT-K5/DEV-01/C` 排除 | 记为「模型泄漏」 | 应记为「**判据假阳性**（`abs_open` 误报写产物）」 | 该格作废理由更正；不涉及模型行为结论 |
| DEV pilot 24/24 `validator_rc=0` | L2 回灌级 | 不变（`validator_rc` 是交付物校验，与沙箱无关） | 无影响 |
| 生产台账 / RUN.lock 未被触碰 | L1 独立复算 | 不变 | 无影响 |
| E1 翻转率（历史三轮） | 基于 A/C 臂步数与采纳率 | 不变（与沙箱无关） | 无影响 |

**⇒ 无一条已有结论需要推翻，但两条的证据等级须下调、一条的作废理由须更正。**

---

## 六、证据清单（审计方本机可复现）

| 项 | 位置 |
|:--|:--|
| 本机复现命令 | 本文 §2.1（可直接粘贴执行） |
| 全量扫描脚本 | `/tmp/probe_sandbox.py`（36 格 / 54 次调用统计） |
| `abs_open` 命中定位 | `/tmp/probe_absopen.py`（K5/DEV-01/C 第 3 次调用上下文） |
| 装置侧证据 | `eval/runs/R-DEV-PILOT-K5/DEV-01/C/postrun.json`（`sandbox=sandbox-exec`）、同目录 `transcript.json`（`sandbox_apply` 报错） |
| 判据源码 | `eval/validators/outer_runner.py` L98（`ESCAPE_ABS_OPEN`）、L112-113（命中入 errors）、L~250（`sandbox_prefix`）、L~730（`tool_run_python`） |
