# EPG (Agent Sen) 工程手册 · 合并版 v2

> **合并说明**：以 `epg_agent_sen.md` 为底本，吸收 `ENGINEERING_HANDBOOK.md` 的 §3.1 层号锚定与 §5.1 A1–A5 归因规则，并按三轮审核修正事实错误与第五波定性。
> **执行依据另见** `第五波_执行步骤方案_v3.1_终稿.md`——本手册是**状态依据**（架构/契约/基线/排障），不是执行 SOP。

EPG (Agent Sen) 工程手册 · Engineering Handbook

| 属性 | 内容 |
| :--- | :--- |
| **项目代号** | **EPG**（External Procedure Governance · 外部规程治理框架）/ 工作区归档名：`Agent Sen` |
| **唯一生效规范** | `EPG_v2_1_规范.md`（EPG v2.1，2026-11-27 定稿） |
| **上游理论纲领** | `ai_v4_3.md`（《AI 数学直觉理论体系 v4.3-Final》，Lean 4 MVA 轨道，研究纲领封板未实证） |
| **真实代码仓库路径** | `<WORKSPACE_ROOT>/agent_sop/`（文档镜像目录仅作单向只读导出，执行以代码仓库为准） |
| **当前工程状态** | **条件已封板（`RUN.lock` mode `444`，`0 <FILL>`）、测试 `174/174` 全绿、生产台账零污染（4 行）、探针覆盖率 `1/6`（仅 `P-01` 就绪）** |
| **当前目标达成判定** | **未达成（默认「未定」态）**——核心治理骨架就位，但第五波真实运行证据为 **0/3**（三臂对照、检索消融、编纂消融待真实执行） |
| **手册基准日期** | 2026-11-28（已吸收第五波开跑前 P0/P1 审核修订） |

> [!IMPORTANT]
> **术语合规声明（严格遵循 EPG v2.1 §0.5 `T-1′` 禁令）**：在冻结底座模型权重的工具型 Agent 架构下，移除外部 Skill 文本与历史检索即退化为裸模型（A 臂），不存在权重级变化。本手册严格执行 `T-1′` 禁令：**禁止将本框架的产出或机制表述为「直觉」「类直觉」或「已内化判据」**，统一使用**「条件性路由（Conditional Routing）」**与**「外部程序性规程（External Procedure）」**（仅在引用历史文献标题、`T-1′` 禁令本身、负面清单 `N5` 及旧版归档说明时作元语言提及）。

---

## 目录 · Table of Contents

1. [项目全景、双轨谱系与角色分工](#1-项目全景双轨谱系与角色分工)
2. [全量文档盘点、效力矩阵与工作区体检发现](#2-全量文档盘点效力矩阵与工作区体检发现)
3. [EPG v2.1 核心架构、分层依赖与防退化红线](#3-epg-v21-核心架构分层依赖与防退化红线)
4. [工程目录结构与工具链契约手册](#4-工程目录结构与工具链契约手册)
5. [数据契约、实验矩阵与分轨统计裁决](#5-数据契约实验矩阵与分轨统计裁决)
6. [第五波封板基线与标准作业程序（Pilot Runbook）](#6-第五波封板基线与标准作业程序)
7. [通道排障、强制报告限制与 v2.2 演进路线图](#7-通道排障强制报告限制与-v22-演进路线图)

---

## 1. 项目全景、双轨谱系与角色分工

### 1.1 项目本质与核心边界

**EPG（External Procedure Governance，外部规程治理）** 是一套面向**冻结底座权重、具备确定性校验器、任务可按 `task_class` 分类的工具型 Agent**（如 WorkBuddy、SCNet 协作 Agent）的外部程序性治理装置：

- **它做什么**：把「什么算按规程达标」外置为确定性校验脚本与预注册判据（§7），把「实际发生过什么」外置为不可篡改的追加式事件台账（`logs/skill_events.jsonl`），并通过四步生命周期（错题指纹触发 → 暂准沙箱 → 三臂与双消融门禁 → 纵向采纳转正/退役）治理外部 Skill 库，防止全局 System Prompt 膨胀与自我报告造假。
- **它明确不做什么（负面清单 `N1–N6`）**：不训练或微调模型权重（`N1`）；不承诺跨底座模型迁移（`N2`）；不在 $n=12$ 小样本下宣称统计显著（`N3`）；当前版本不设人力/成本节约终点（`N4`）；永久不宣称产生「直觉 / 权重内化」（`N5` / `T-1′`）；不对未登记 `task_class` 作泛化主张（`N6`）。

### 1.2 双轨演进谱系（从数学形式化纲领到 Agent 外部规程治理）

本项目包含两条历史同源但**代码库、验证对象与工程状态完全独立**的轨道，严禁交叉混用验收结论：

```mermaid
flowchart LR
    subgraph Track1["上游理论轨：AI 数学直觉理论体系 (Lean 4 / mva/)"]
        T1["v1 算子 → v2 规则 → v3 语法立法"] --> T2["v4 耦合架构 → v4.1 双层沙箱"]
        T2 --> T3["v4.2 采纳驱动 → v4.3-Final 封板研究纲领"]
        T3 --> MVA["mva/ Lean 4 闸门脚本<br/>(no_global_check.py / scan_adoption.py)<br/>状态：研究纲领未实证，12 处正则 bug 待修"]
    end

    subgraph Track2["主工程轨：EPG 外部规程治理 (Python / agent_sop/)"]
        E0["v1.0/v1.1 SOP<br/>(agent_sop.md, 已废止)"] --> E1["EPG v2.0 + v2.0.1 勘误<br/>(已作废归档)"]
        E1 --> E2["EPG v2.1 唯一生效规范<br/>(T-1' 禁令 / 分轨统计 / --mode eval)"]
        E2 --> W5["第五波封板完成态<br/>(RUN.lock 444 / 174 单测全绿 / 待试跑 12题×5臂)"]
    end

    T3 -. "裁剪自愿采纳、包级隔离、预注册锁思想<br/>剥离权重训练与心理构念" .-> E0
```

### 1.3 三方权责分离模型（红线 5「测量者与被测量者分离」落地）

| 角色 | 主体 | 权限与核心职责 | 严禁越界红线 |
| :--- | :--- | :--- | :--- |
| **项目负责人 / 裁决方** | **何工（何晓健）** | 拍板业务真实参数（模型选型、浮动别名风险接受、本轮工具使用边界、系统提示宪章授权、真封板放行） | 不手改脚本计算的 SHA-256 或测试回执 |
| **工程实现方（写码方）** | **SCNet** | 在 `agent_sop/` 编写校验器、记账器、评测模式、题库夹具与单元测试；执行无副作用复核 | **严禁编造或预填任何 Agent 实验运行结果**；严禁替负责人填写业务 `<FILL>` 值 |
| **独立审核与外层包装方** | **WorkBuddy** | 交叉审计文档与代码、独立复跑测试并落盘 `RESULT.log`、在宿主机外层注入环境变量执行 API 探针、与何工联署封板（`WorkBuddy/何晓健`） | 严禁代替写码方静默修改业务代码；被测 Agent 运行时对 `skills/` 与 `skill_events.jsonl` 严格只读 |

---

## 2. 全量文档盘点、效力矩阵与工作区体检发现

### 2.1 工作区全量文件效力总表（统一相对路径）

| 类别 | 文件路径（相对镜像根目录） | 版本 / 日期 | 当前效力状态 | 用途与阅读指引 |
| :--- | :--- | :--- | :--- | :--- |
| **唯一生效规范** | `./EPG_v2_1_规范.md` | v2.1 (2026-11-27) | **唯一生效（Normative）** | EPG L1–L6 + R 全部规则、判据总表（§7）与模板权威来源 |
| **综合审计与推进总账** | `./三端口审核意见_综合判定.md` | §0–§23 (2026-11-28) | **现行权威台账（Active）** | 三端口辨析 + 第 1～6 波工程落地、封板与独立复核全记录 |
| **第五波前置与探针契约** | `./第五波_限制说明与探针字段映射.md` | 2026-11-28 更新 | **现行有效（Active）** | 第五波报告必附的 **6 条固定限制说明** + `RUN.probes.json` 精确映射表 |
| **下一版本工程待办** | `./V2_2_TODO_SCNet待办.md` | 2026-11-28 更新 | **现行待办（Backlog）** | 封板后锁定的 v2.2 待修缺陷与解封迁移清单 |
| **上游理论封板纲领** | `./ai_v4_3.md`（及 `./ai_v4_3.html`） | v4.3-Final (11-24) | **理论纲领（未实证）** | Lean 4 数学形式化研究纲领；含 2 处待修勘误（见 §2.2） |
| **历史阶段审计记录** | `./目标达成判定.md`、`./GPT Auditing.md`、`./Scnet auditing.md`、`./8文件审核_二次回关记录.md` | 2026-11-25～27 | **历史审计记录（只读）** | 确立双层「未达成」定性与多轮交叉审计演进证据链 |
| **历史提案与专项审计** | `./SCNet审核评估与框架迭代记录.md`、`./SCNet技术审核记录.md`、`./目标达成判定与测试落成_对话归档.md` | 2026-11-24～25 | **历史归档（只读）** | 七层旧编号已作废；`mva/` Lean 闸门审计不可替代 EPG Python 验收 |
| **通道诊断数据包** | `./scnet-diagnostics-2026-11-28T01-50-14-707Z.json` | 2026-11-28 09:50 CST | **运维排障取证包** | `计算服务.app` v4.2.1 (`darwin/arm64`) 运行时与 MCP 断流日志快照 |
| **合规归档件（5 份）** | `./archive/` 下 5 份 `.md` | 2026-11-24～27 | **已作废（首行已加注）** | `EPG_v2_0_规范.md`、`EPG_v2_0_1_勘误.md`、预测稿 v0/v1.0、v1.1 任务总结 |
| **根目录残留旧稿（⚠️）** | `./agent_sop.md`、`./EPG_v2_0_规范.md`、`./EPG_v2_0_1_勘误.md`、`./gemini-code-1795742498684.md` | 2026-11-24～27 | **已废止（严禁引用）** | 镜像根目录未清理旧副本，工程执行一律只认 `./EPG_v2_1_规范.md` |
| **上游历史演进稿** | `./ai_v1_v4.md`、`./ai_v4_1.md`、`./ai_v4_2.md` | 2026-11-23～24 | **已被 `ai_v4_3.md` 取代** | 数学理论体系早期迭代存档 |

### 2.2 工作区体检发现的残留不一致项（Workspace Hygiene Alerts）

> [!WARNING]
> 1. **切勿误引镜像根目录下的未加注旧规范副本**：`./agent_sop.md`、`./EPG_v2_0_规范.md`、`./EPG_v2_0_1_勘误.md` 与 `./gemini-code-1795742498684.md` 均已废止，执行只认 `./EPG_v2_1_规范.md`。
> 2. **`EPG_v2_1_规范.md` 目录树单行笔误**：目录树示意图仍写 `├── EPG_v2_0_1_规范.md`，实应为 `EPG_v2_1_规范.md`；且 `ablation_R.md` / `ablation_C.md` 仅作只读视图或不再手工维护，唯一合法出数口为 `derive_metrics.py --mode eval` 产出的 `eval_report.json` + `eval_report.md`。
> 3. **第五波封板前置清单时间差**：`./第五波_限制说明与探针字段映射.md` 第三节记录的是 11-27 20:28 封板前的阻塞快照（已于同日 21:47 闭合），但第一节的 **6 条限制说明** 已同步至最新状态，属报告必附正文。
> 4. **上游理论文件 `ai_v4_3.md` 待修项（不阻塞 EPG 轨，重开 MVA 前必修）**：① §5.4 第 3 项将 $1-\mathrm{FPR}$ 误标为下界（因 $\mathrm{FPR}_{\mathrm{obs}} \le \mathrm{FPR}_{\mathrm{true}}$，故 $1-\mathrm{FPR}_{\mathrm{obs}} \ge 1-\mathrm{FPR}_{\mathrm{true}}$ 实为**上界估计**）；② §5.1 消融 0 解读句将合取组合打平过度归因为「语法内分工被证伪」；③ `ai_v4_3.html` 首张表重复渲染表头。

---

## 3. EPG v2.1 核心架构、分层依赖与防退化红线

### 3.1 六层一区（`L1–L6 + R`）单向依赖架构

EPG v2.1 严格实行**职责正交与单向数据流**。任何下层均不得反向改写 `L1` 声明或私自修改 `R`（§7）的预注册阈值；修改任一阈值必须升版（§7.3）：

```mermaid
flowchart TD
    L1["L1 声明层 (§零)<br/>主张 C1-C6 / 负面清单 N1-N6 / 禁令 T-1'"]
    L2["L2 护栏层 (§一 + 模板一 §4)<br/>五条红线 + 确定性校验器 (check_*.py)"]
    L3["L3 路由层 (§二 + skills/routing.md)<br/>决定本次是否加载 (≤30条, 单条≤40字)"]
    L4["L4 注册表层 (§A + skills/registry.md)<br/>存在性与哈希授权 (I1-I6, fail-closed)"]
    L5["L5 闭环层 (§三 四步闭环)<br/>错题捕获 → 暂准入库 → 三臂门禁 → 采纳转正/退役"]
    L6["L6 台账层 (§B + logs/skill_events.jsonl)<br/>append-only 唯一事实源 (不改/不判/不自报)"]
    R["R 判据区 (§七 13条预注册阈值)<br/>derive_metrics.py (--mode prod / --mode eval)"]
    P["probe/ 探针集 (当前仅 P-01 就绪)<br/>廉价报警 (仅降为可疑，不进裁决与分母)"]

    L5 -->|读取路由描述| L3
    L5 -->|核验身份/哈希/权限| L4
    L5 -->|调用硬护栏| L2
    L6 -->|记录客观事件流| R
    R -->|仅经 R-1 变更声明状态| L1
    P -.->|复现失败则触发可疑报警| L1
```

> **层号权威锚定（防漂移）**：全项目仅认 `L1–L6 + R` 层号。历史文件 `SCNet审核评估与框架迭代记录.md` 中的 `L0–L6` 七层骨架及 `claims.md`、`gates/registry.md`、`adjudication/*.md` 均不在现行规范内，严禁创建或引用。

### 3.2 五条防退化红线（Core Anti-Degradation Redlines）

1. **红线 1 · 严禁污染全局 System Prompt（反全局绑架）**：单任务特例规则严禁写入 `SYSTEM_PROMPT.md` 或全局记忆；所有 Skill 的 `writes_global` 必须恒为 `false`。
2. **红线 2 · 确定性优先于口头叮嘱（硬护栏）**：凡可脚本校验的不变量必须落为确定性校验脚本并在封板前完成探针正/反例自证；不可脚本化的语义部分须在 Skill 模板 §4 显式列为「人工抽检项」。
3. **红线 3 · 不强迫使用，看「自愿采纳」（去污染验证）**：测试与评估新 Skill 时严禁在用户指令中暗示/强制调用目标 Skill；「自愿」仅以台账 `loaded(forced=false)` 为准。
4. **红线 4 · 定期三臂对照**：路由层真正的对手是「全量常驻（B）」，上线裁决必须同轮跑齐 **A（裸模型）/ B（全量常驻）/ C（按需路由）**，并辅以检索消融（C2）与编纂消融（C3）。
5. **红线 5 · 测量者与被测量者分离（反自证）**：调用数、通过率、返工数严禁写入 Skill frontmatter；`SYSTEM_PROMPT.md`、`skills/`、`logs/skill_events.jsonl` 对被测 Agent **全部只读**，台账仅由外层包装器（`record_run.py`）写入。

### 3.3 L1 可证伪声明体系（`C1–C6`）与状态机

| 声明 | 核心主张 | 对应探针（现状） | 状态机合法跃迁与撤回铁律（`R-1`～`R-4`） |
| :---: | :--- | :---: | :--- |
| **C1** | 按需路由（C）不劣于全量常驻（B），且不乱触发 | `P-01`（✅ 已就绪） | • **五种状态**：`未定`（默认） / `成立` / `可疑` / `失效` / `挂起`<br>• **当前全量状态**：C1–C6 全部处于 **`未定`**（`claim_status` 事件 = 0，触发 B.5 `E6`）<br>• **`R-1` 双写约束**：状态变更只写 `EPG_v2_1_规范.md` §0.5 表 + 台账 `claim_status` 事件<br>• **`R-3` 恢复门槛**：失效撤回后恢复须重跑证据并新封 `RUN.lock`，禁引旧数据 |
| **C2** | 增益不是主要来自历史案例/轨迹检索 | `P-02`（⬜ 待补） | 同上（$n=12$ 时关检索下降 $\ge 2$ 题即否证撤回；下降 $1$ 题置 `可疑`） |
| **C3** | 增益来自技能实质内容，而非等长结构化占位文字 | `P-03`（⬜ 待补） | 同上（与等长占位技能 `C'` 对照，$n=12$ 时 $k_C - k_{C'} < 2$ 题即撤回） |
| **C4** | 全部采纳指标及三臂/消融结果可仅由台账独立重算 | `P-04`（⬜ 待补） | 报告中任一数字无法由 `derive_metrics.py` 逐位复现即否证 |
| **C5** | 结构预算不膨胀、不越权（见 §3.4 硬预算） | `P-05`（⬜ 待补） | 任一预算超限或出现 `writes_global: true` 即否证 |
| **C6** | 退役干净无残影（`archive/` 不在路由表，哈希一致） | `P-06`（⬜ 待补） | 出现未退役或 `sha256:12` 不一致且当轮未修复即否证 |

### 3.4 全局结构硬预算与 L4 注册表六条不变量（`I1–I6`）

| 预算项 / 不变量 | 硬上限 / 规则定义 | 当前仓库实测值（2026-11-28） | 机械守护脚本 |
| :--- | :--- | :--- | :--- |
| `SYSTEM_PROMPT.md` 字数（判据 12） | **$\le 600$ 字**（不含空白字符） | **525 字**（PASS，sha256 `9c140c06…`） | `seal_run.py` 封板校验 |
| `skills/routing.md` 预算（判据 11） | **$\le 30$ 条**，单条描述 **$\le 40$ 字** | **1 / 30 条**（`skill_001`） | `registry_sync.py --check` |
| 常驻区 / 暂准区容量（判据 13） | `core ≤ 20`，`probation ≤ 8` | `core = 0`，`probation = 1`（`skill_001@2`） | `registry_sync.py --check` |
| **I1** 版本唯一与单活 | `(skill_id, ver)` 唯一；同 ID 至多一条 `core/probation` | `@1` superseded（文件归档于 `archive/`），`@2` probation（PASS） | `registry_sync.py --check` |
| **I2** 内容哈希强绑定 | 注册表 `sha256:12` == 磁盘文件真实字节前 12 位 | `@1=c6dc885f350b`，`@2=92392b6ec1de`（PASS） | `registry_sync.py --check` |
| **I3** 三处状态一致 | `registry.md` ↔ `routing.md` ↔ `skills/{core,probation,archive}/` | 2 条注册、0 违例（已清理幽灵 `002/003`） | `registry_sync.py --check` |
| **I4** 零越权约束 | `writes_global = false` 且 `requires_tools ⊆ 工具快照` | 全部 `false`（PASS） | `registry_sync.py --check` |
| **I5** 预算同源派生 | 注册表预算严格引用判据 11 / 13 | PASS | `registry_sync.py --check` |
| **I6** 只增不改可追溯 | 修改必 `ver + 1` 新增行，旧行标 `superseded` | PASS | `registry_sync.py --generate` |

---

## 4. 工程目录结构与工具链契约手册

### 4.1 真实运行工作区目录树（`agent_sop/`）

```text
agent_sop/
├── SYSTEM_PROMPT.md                  # 极简全局宪章（525 字不含空白；含 T-1′ 否定声明与只读边界）
├── EPG_v2_1_规范.md                  # 唯一生效治理规范（v2.1）
├── archive/                          # 废止规范与历史预测稿（首行强制加注「已作废」）
├── skills/
│   ├── routing.md                    # 唯一路由表（当前 1/30 条：skill_001_monthly_close_recon）
│   ├── registry.md                   # L4 注册表（registry_sync.py 生成，禁手改；@1 superseded, @2 probation）
│   ├── core/                         # 常驻技能区（当前为空，≤ 20）
│   ├── probation/                    # 暂准观察区（当前含 skill_001_monthly_close_recon.md @ ver 2，≤ 8）
│   └── archive/                      # 历史/退役技能留档区（含 skill_001@1 历史版本）
├── probe/                            # 探针覆盖率 1/6（仅 P-01 就绪；P-02..P-06 列入 v2.2 待办）
│   ├── P-01.md                       # C1 探针定义（绑定 summary.csv / detail.csv 真实 SHA-256）
│   └── P-01/input/                   # P-01 固定双表输入夹具（summary.csv + detail.csv）
├── eval/
│   ├── RUN.lock                      # 已封板预注册条件锁（mode 444, 0 个 <FILL>, 15 字段全齐）
│   ├── RUN.probes.json               # 首尾模型版本探针契约（当前 status="partial", start 已填, end 待跑后补）
│   ├── probe_receipt.json            # 4 次真实温度/版本探针脱敏回执（sha256: c86959a0…）
│   ├── tools_snapshot/               # 工具快照冻结目录（含 tools_snapshot.json + mcp_tools_export.json）
│   ├── eval_mode_spec.md             # --mode eval 纯契约规格书（16 KB，§1–§8）
│   ├── V2_2_TODO.md                  # v2.2 待办工程规格
│   ├── golden_dev.md                 # 开发池定义（12 题：DEV-01..12，可反复调路由，禁作证据）
│   ├── golden_holdout.md             # 验收池定义（12 题：HLD-01..12，按轮消耗，跨轮复用整轮作废）
│   ├── candidate.md                  # 候选补池定义（12 题：CAND-01..12，与 dev/holdout 零哈希重叠）
│   ├── fixtures/                     # 36 个题目目录 × 2 CSV = 72 个真实测试夹具文件
│   ├── tools_export.py               # 外层 MCP 工具 schema 实拉导出脚本
│   └── validators/                   # 核心确定性校验、记账、封板与评测工具集
│       ├── check_recon.py            # P-01 / skill_001 双表勾稽专用验收器 + 样板
│       ├── record_run.py             # 路径 A 外层 CLI 原子记账器
│       ├── derive_metrics.py         # 唯一合法指标重算器（--mode prod 生产 / --mode eval 实验）
│       ├── seal_run.py               # RUN.lock 条件冻结与防篡改封板器
│       ├── run_arms.py               # 多臂实验命令编排器（默认 dry-run）
│       ├── probe_temperature.py      # 端点温度生效与确定性 4 次探针工具
│       ├── pool_lib.py               # 题库解析、规范化摘要与输入哈希公共库
│       ├── pool_check.py             # 三池容量、场景覆盖、反例数与跨池 SHA-256 去重校验器
│       ├── registry_sync.py          # L4 注册表生成与 I1–I6 一致性校验器
│       ├── len_match.py              # 编纂消融 C′ 等长占位技能机械核对器
│       ├── RESULT.log                # 符合 B.7 规范的测试回执（UTC/命令/Python 3.13.12/174全绿/sha）
│       └── tests/                    # 174 条离线兼容单测与端到端回归套件（run_tests.py + _minipytest.py）
└── logs/
    ├── error_ledger.md               # 错题本（带归一化 fingerprint 与 open/fixed/stale 状态机）
    ├── skill_events.jsonl            # L6 唯一事件事实源（当前 4 行基线，sha256: 5e3bb45d…）
    └── ledger_gaps.md                # E4 漏记或历史不可复现缺口登记册
```

### 4.2 核心脚本 CLI 契约与退出码速查（Toolchain Reference）

#### （1）`check_recon.py` —— 双表财务/运营勾稽专用验收器（样板）

- **定位**：服务 `skill_001_monthly_close_recon` 与 `P-01` 的确定性校验器；**只输出报告与退出码，绝对不写 `skill_events.jsonl`**。
- **输入与输出**：读取 `<dir>` 下两张表（`summary.csv` + `detail.csv`，主键列 `account_id`，金额列 `amount`），在**当前工作目录（CWD）**输出 `recon_report.json`。
- **双命名空间隔离（严禁混淆）**：

| 命名空间 | 取值与精确含义 | 消费方 |
| :--- | :--- | :--- |
| **业务判定码 `verdict_rc`**（写入 `recon_report.json`） | `0` = `PASS`（主键集合相等且 $\max\lvert\text{diff}\rvert \le 0.01$）<br>`2` = `CONTRACT`（缺列或金额不可解析）<br>`3` = `SHAPE`（主键集合不匹配 / 行数缺失，记入 `unmatched_keys`）<br>`4` = `TOLERANCE`（差额 $> 0.01$） | `record_run.py` 提取写入台账 `validator_rc` 字段 |
| **进程退出码 `exit_code`**（Shell `$?`） | `0` = 符合 `--expect` 预期<br>`1` = 与 `--expect` 预期相反<br>`2` = CLI 用法错误或输入目录不存在（不产出报告） | 外层 Shell / 自证测试断言 |

```bash
# 正例探针自证（在 probe/P-01 子目录内运行，避免在仓库根目录留下 recon_report.json 脏文件）
(cd probe/P-01 && PYTHONDONTWRITEBYTECODE=1 python3 ../../eval/validators/check_recon.py --input input --expect rc0)
```

#### （2）`record_run.py` —— 路径 A 外层 CLI 原子记账器

- **职责**：在单次 Agent 任务执行完毕后由外层包装器调用；自动运行验收器获取真实 `verdict_rc`、实算当前 `RUN.lock` 的 `lock_sha256` 与 `skill_version`，向 `logs/skill_events.jsonl` 原子追加事件组。
- **既有防篡改与防重放规则**：
  - **防覆盖拦截**：`--manual-override` **仅在验收器无判定时允许使用**；若验收器已有判定仍企图人工覆盖，直接拒绝并以 **`exit 4`** 退出。
  - **防重放保护**：同一确定性 `task_id` 重复调用拒绝写入，返回 **`exit 3`**；缺必填参数（如 `--output`）返回 **`exit 2`**。
  - **缺省兜底**：`steps` / `tokens` 未采集时写 `0` 并在 `detail` 显式标记 `steps_tokens=unknown`；逐次通过 `--model-observed` 记录 API 响应体真实返回的 `model` 字段。

> [!CAUTION]
> **开跑 50 次真实运行前必须核查并微修的两处 `record_run.py` 实操卡点（不触碰 `RUN.lock`，无需解封）**：
> 1. **C 臂 Q1 无观测源（本轮不出数）**：现行代码对 `arm != A` 一律写 `loaded`，非 A 臂 Q1 恒 100%。**修法不是加 `--not-loaded` 开关**——开关只是把判断权从代码搬到人，仍违反红线 3（`--model-observed` 合法是因转写观测，`--loaded` 不合法是因要求判断）。本轮 Q1 记 `not_applicable`，改以 `integrity.json` 作处置完整性 gate（详见执行方案 v3.1 §五·补）。
> 2. **2 道反例题（`HLD-11` / `HLD-12`）的记账死锁**：这两题的夹具含自洽 CSV（`check_recon.py` 会稳定返回 `verdict_rc=0`），若直接传 `--manual-override` 会撞上「验收器已有判定 → `exit 4`」死锁；`HLD-11`/`HLD-12` 本轮剔除（n=10），不再需要该通道；`misfire` 事件写入留待 v2.2-4。

#### （3）`derive_metrics.py` —— 双模唯一合法出数引擎

| 运行模式 | 标准调用命令 | 核心行为与强制不变量 |
| :--- | :--- | :--- |
| **生产纵向模式**<br>（默认 `--mode prod`） | `python3 eval/validators/derive_metrics.py --log logs/skill_events.jsonl --window 28d --class all --as-of YYYY-MM-DD` | • 静默跳过首行 `_schema` 元数据头行（`B.5 E1`）<br>• 自动排除 `task_class="probe"` 与含 `exp_meta` 的实验行（双向隔离）<br>• 输出 **Q1**（条件采纳率 + 单列 `used` 执行率）、**Q2**（误触发）、**Q3**（一次通过率，严格按首条 `validator_rc == 0` 判定，二次通过单列）、**Q4**（轮次与 Token，优先取 `validator` 首条、无 `validator` 回退 `used`；`steps`/`tokens` 为 `0` 或未提供时不计入均值，防止 `unknown` 压低均值）、**Q7**（退役与状态） |
| **实验裁决模式**<br>（`--mode eval`） | `python3 eval/validators/derive_metrics.py --log logs/skill_events.jsonl --mode eval --round R-20261127-01 --as-of YYYY-MM-DD` | • **三臂与双消融的唯一合法出数口**（`--as-of` 为必填参数，缺参 `exit 2`），产出 `eval_report.json` 与 `eval_report.md`<br>• **整轮拒绝（Whole-Round Rejection）**：若本轮含非法 `(arm, condition)`、`lock_sha256` 失配、`model_mismatch`，或浮动别名下零 `model_observed` 证据（`no_model_evidence`, P3），该轮整体剔除，判 `INSUFFICIENT`（**`exit 3`**）<br>• **配对完整性（Fail-Whole-Case）**：按 `(round_id, case_id)` 聚合，缺臂用例整组丢弃 |

#### （4）`seal_run.py`、`run_arms.py`、`probe_temperature.py` 与辅助校验工具

| 脚本 | 核心职责与防呆门禁 |
| :--- | :--- |
| `seal_run.py` | 校验并冻结 `eval/RUN.lock` 全部 **15 个字段**（含 `thinking_level`，按模型查 `thinkingLevelMap`）。四重硬拒封（`exit 2`）：`<FILL>` 残留、台账已有本轮数据、浮动别名缺 `RUN.probes.json` 的 `start` 探针、`--tools-snapshot` 路径无效。封后自动追加 `FLOATING_WARN` 进 `note` 并 `chmod 444`。 |
| `run_arms.py` | 实验编排器：读取 `golden_holdout.md` 生成 10 题 × 5 臂 = 50 条标准命令及确定性 12 位 `task_id`。默认 `--dry-run`；未封板状态下硬拒绝 `--i-know-this-writes-ledger`。 |
| `probe_temperature.py` | 默认 `--dry-run` 不读凭据、不发请求；`--execute --receipt-out <path>` 读环境变量发 **4 次请求**（`start_probe` T=0、`t0_b` T=0、`t1` T=1.0、`end_probe` T=0）并写脱敏回执。 |
| `pool_lib.py` / `pool_check.py` | 校验三池各 12 题、$\ge 3$ 类场景、$\ge 2$ 反例题、72 个 CSV 齐全且跨池输入 SHA-256 零重叠。 |
| `registry_sync.py` | `--generate` 机械更新 `registry.md`；`--check` 核验 `I1–I6`，违例 `rc=1`。 |
| `len_match.py` | 核对 `C'` 等长占位技能：字数在 `C` 的 $\pm 10\%$ 内、四节结构完整、`requires_tools` 一致、无领域词。 |
| `tests/run_tests.py` | 零依赖离线测试运行器（174 条全绿，含自持未封 `LOCK_TEMPLATE` 漂移守卫）。 |

---

## 5. 数据契约、实验矩阵与分轨统计裁决

### 5.1 L6 事件台账（`logs/skill_events.jsonl`）字段字典

台账遵循 **append-only、一行一 JSON、UTC 单调不减**。首行 `_schema` 头行静默跳过。合法事件枚举：`task_start` / `loaded` / `used` / `rework` / `misfire` / `validator` / `retire` / `probe_run` / `claim_status` / `correction`。

```json
{
  "ts": "2026-11-28T02:00:00Z",
  "event": "validator",
  "task_id": "run_9f8a7b6c5d4e",
  "task_class": "monthly_close",
  "skill_id": "skill_001_monthly_close_recon",
  "forced": false,
  "steps": 5,
  "tokens": 4120,
  "validator_rc": 0,
  "detail": "verdict=PASS(0); process_rc=0",
  "exp_meta": {
    "round_id": "R-20261127-01",
    "case_id": "HLD-01",
    "arm": "C",
    "condition": "retrieval_on",
    "lock_sha256": "<64-hex-sha256-of-sealed-RUN.lock>",
    "skill_version": 2,
    "model_observed": "SCNet-Max"
  }
}
```

> **Schema 对齐说明**：上例与现行 `record_run.py` 实测输出保持一致（`task_class: "monthly_close"`、`validator` 行带 `forced` 布尔值、`manual_override` 记于 `detail` 字段）；将 `manual_override` 升为顶层独立布尔键并纳入 `derive_metrics.py` Q3 判定列为 v2.2 规范对齐项。

**归因规则 A1–A5**：
- **A1** 每个 `task_id` 恰好一条 `task_start`；重试不新开 ID，记 `rework`。实验按 `(round_id, case_id)` 配对聚合。
- **A2** `loaded` 须与同 `task_id` 的 `task_start` 配对；孤立 `loaded` 记 orphan 并排除。
- **A3** `forced=true` 的 `loaded` 不计入 Q1 分子。
- **A4** 跨日按 UTC 切窗，按 `task_start` 时刻归窗。
- **A5** 同 `task_id` 首条 `validator_rc ≠ 0` 记失败；后续 `rc=0` 单列"二次通过"，不混入一次通过率。首条 `rc=0` 且 `manual_override=true` 亦不计入。

> ⚠️ **本轮 Q1/Q2 失效声明**：A3/Q1 在本工具链上无真实观测源（`record_run.py:343` 对非 A 臂无条件写 loaded），Q1 恒 100% 为机械产物，**本轮记 not_applicable、不得引用**；A2/Q2 因 `record_run` 不写 `misfire`，Q2 恒 0、误触发不可观测。详见执行方案 v3.1 §五·补。

### 5.2 同轮五配置实验矩阵（三臂 + 两项消融同轮一次性消耗）

每轮预注册验收在**同一封板 `RUN.lock`** 下对 `golden_holdout` 的 10 题（`HLD-01`～`HLD-10`）执行 **5 组配置（共 $10 \times 5 = 50$ 次独立运行）**；`HLD-11`/`HLD-12` 反例题本轮不使用，本轮结束后消耗的 `HLD-01`～`HLD-10` 整体作废并从 `candidate.md` 补池：

| 配置代号 | `exp_meta.arm` | `exp_meta.condition` | 上下文注入与路由设置 | 服务的假说 / 查询 |
| :--- | :---: | :---: | :--- | :--- |
| **1. 裸模型基线** | `A` | `retrieval_on` | 仅 `SYSTEM_PROMPT.md`，**不挂载 `routing.md` 与任何 Skill** | 工具化价值基线（$k_C \ge k_A,\ s_C \le s_A$） |
| **2. 全量常驻对手臂** | `B` | `retrieval_on` | 将被测技能库全文常驻注入上下文 | **C1 核心非劣性对手** |
| **3. 按需路由主臂** | `C` | `retrieval_on` | 挂载 `skills/routing.md`，由 Agent 自主决定是否加载目标 Skill | **主实验臂**（参与 C1、Q5、Q6） |
| **4. 检索消融臂** | `C` | `retrieval_off` | 与主臂 `C` 相同，**关闭历史案例/轨迹/向量相似任务召回** | **Q5 / 声明 C2** |
| **5. 编纂消融臂** | `C'` | `retrieval_on` | 路由命中时注入经 `len_match.py` 核验的**等长无领域信息占位技能** | **Q6 / 声明 C3** |

> 非法组合（如 `(A, retrieval_off)`、`(B, retrieval_off)`、`(C', retrieval_off)`）一旦入账，`--mode eval` 立即触发**整轮拒绝**并返回 `exit 3`。

### 5.3 分轨统计裁决总表（$n = 12$ 离散题数轨 vs. $n \ge 30$ 连续百分点轨）

| 裁决维度 | **$n = 12$（当前每轮标准离散口径）** | **$n \ge 30$（大样本连续口径 + McNemar $p < 0.05$）** | 触发否证后的处置 |
| :--- | :--- | :--- | :--- |
| **工具化价值门槛** | $k_C \ge k_A$ 且平均步数 $s_C \le s_A$ | $p_C \ge p_A$ 且 $s_C \le s_A$ | 不满足 $\implies$ 整体回滚该技能 |
| **C1 路由非劣性**（判据 7） | $k_C \ge k_B - 1$ 题 且 $m_C \le m_B$（反例题 $m_C = 0$）<br>*注：1 题 = 8.33 pp 属小样本弱化口径；本轮 `deterministic_t0=false` 下仅标 `conditional`* | $p_C \ge p_B - 5\text{ pp}$ 且 $m_C \le m_B$ | 否证 $\implies$ 撤回 C1，禁止转正 |
| **C2 检索消融**（判据 10 / Q5） | $\Delta k_R = k_{C,\text{on}} - k_{C,\text{off}}$：<br>• $\le 0$ 题：C2 成立；$= 1$ 题：置 `可疑`；**$\ge 2$ 题**：C2 否证撤回 | $> 5\text{ pp}$ 否证撤回，$\le 5\text{ pp}$ 成立 | 否证 $\implies$ 技能退役，转投检索与索引 |
| **C3 编纂消融**（判据 10 / Q6） | $\Delta k_C = k_C - k_{C'}$：<br>• **$\ge 2$ 题**：C3 成立；$\in \{0,1\}$ 题：形式效应撤回；$\le -1$ 题：内容有害撤回 | $> 5\text{ pp}$ 成立，$\lvert\Delta\rvert \le 5\text{ pp}$ 形式效应，$< -5\text{ pp}$ 有害 | 否证 $\implies$ 技能一票否决退役 |
| **天花板效应保护** | 若三臂接近全过导致无法拉开 $\ge 2$ 题差距，**只能判 `INSUFFICIENT`（题面无区分度）**，严禁写成「无增益」或「通过」 | 同左 | 升级题库难度后新封 `RUN.lock` 重测 |
| **纵向转正 / 退役**（4 周窗） | **转正**：自然出现 $\ge 3$ 次 + `Q1 ≥ 50%` + 三臂与双消融全过 + 零误触发；**退役**：`Q1 < 20%`（$\ge 3$ 次），或累计误触发 $\ge 3$ 次，或三臂/消融否决 | 同左 | `registry_sync.py` 同步移档并移出 `routing.md` |

---

## 6. 第五波封板基线与标准作业程序

### 6.1 第五波定位与已封板生产基线（`R-20261127-01`）

> **第五波定性：仪器验收轮（Instrument Acceptance Run），不产出 C1–C3 裁决。** 四条验收目标：① `check_claim.py` 判对判错（HLD-10 如实报→rc0）；② 五臂 `validator_rc` 能分化（DEV 试跑先验）；③ `steps`/`tokens` 真实记录；④ 尾探针闭合。**本轮任何 k/Δ 数值不得作为 C1–C3 结论引用。** 理由：11/12 题答案"全平"（哑答案 91.7%）；T=0 非确定；Q1/Q2 双双不可用。

> [!NOTE]
> **第五波核心目标定性：端到端流水线贯通试跑（Pipeline Pilot Run）**。
> 鉴于探针已实测 `SCNet-Max` 在 `T=0` 下存在剧烈非确定性（489 字符 vs 2 字符），且当前 36 题夹具偏易（32 PASS / 4 TOLERANCE，易触发天花板效应），**本轮的首要工程验收目标是跑通 50 次真实调用、实时记账、尾探针闭合与 `--mode eval` 自动结算闭环**，而非指望本轮直接产出 `C1–C3` 的正式通过结论。

| 基线维度 | 当前冻结值 / 实测指纹 | 校验状态与备注 |
| :--- | :--- | :--- |
| **`eval/RUN.lock` 权限与完整度** | `-r--r--r--`（`0444`），`0` 个 `<FILL>`，15 项 `FIELDS` 全齐 | 已封板；禁止无授权 `--unseal` |
| **轮次标识（`round_id`）** | `R-20261127-01`（锁内 `holdout_round: 1`；`round_id` 见 `RUN.probes.json`） | 记账 `--round` 必须严格传此值 |
| **被测模型与跑日标记** | `model = SCNet-Max` / `model_version = SCNet-Max@2026-11-27` | 浮动别名（锁 `note` 已含 `FLOATING_WARN`） |
| **采样与思考参数** | `temperature = 0` / `top_p = 1` / `thinking_level = high` | 经 `SCNet-Max` 的 `thinkingLevelMap` 查表合法 |
| **封板联署人（`sealed_by`）** | `WorkBuddy/何晓健` | 测量与被测分离；控制集中已记入限制说明 |
| **核心资产哈希（前 8～12 位）** | `system_prompt`: `9c140c06…`（525 字）；`routing`: `2a06ac5b…`；`tools_snapshot`: `7807afd6…`；`dev/holdout`: `d25a45b9fdd4` / `a91751e149dc`；`skill_001@2`: `92392b6ec1de` | 全部由脚本实算落盘，与磁盘字节逐位一致 |
| **温度与版本探针回执** | `eval/probe_receipt.json` sha256 = `c86959a020ee49da855f0f47c19303fe3b33be412669d1bb1efd6c7f79bad39b` | `RUN.probes.json` 当前 `status="partial"`，`start` 已填，`end=null` |
| **测试套件与生产隔离基线** | 单元测试 **`174 / 174 PASS`**；生产台账 **4 行**（`5e3bb45d…`）；生产输出（`--as-of 2026-11-27`）stdout sha256 **`03b73e41…`** | 跑前不可污染；跑后仅追加带 `exp_meta` 实验行，生产口径输出须保持不变 |

### 6.2 第五波真实实验标准执行手册（Step-by-Step Runbook）

> [!CAUTION]
> **开跑前硬门禁**：先完成 §4.2(2) 注明的 `record_run.py` 两处微修（C 臂按需加载开关 + 反例题跳过 `check_recon.py` 通道），再用 `golden_dev` 单题打通全链路，**确认无误后再消耗一次性的 `golden_holdout`**。本轮严禁调用 `Open-WebSearch`。

#### Step 1：跑前基线无损自检（零副作用）

```bash
cd <WORKSPACE_ROOT>/agent_sop
PYTHONDONTWRITEBYTECODE=1 python3 eval/validators/tests/run_tests.py
PYTHONDONTWRITEBYTECODE=1 python3 eval/validators/registry_sync.py --check
PYTHONDONTWRITEBYTECODE=1 python3 eval/validators/pool_check.py
wc -l logs/skill_events.jsonl && shasum -a 256 logs/skill_events.jsonl
```

#### Step 2：准备 `C'` 等长占位技能并导出 60 条编排计划

```bash
# 1. 核对 C' 等长占位文件
python3 eval/validators/len_match.py \
  --orig skills/probation/skill_001_monthly_close_recon.md \
  --placeholder eval/placeholder_skill_001.md

# 2. 导出 10 题 × 5 臂 = 50 条编排计划（dry-run 零写入）
python3 eval/validators/run_arms.py --pool eval/golden_holdout.md --round R-20261127-01 --dry-run
```

#### Step 3：外层逐题真实执行与 `record_run.py` 实时记账

按随机化后的 `(case_id, arm, condition)` 顺序逐次调用 `SCNet-Max`（`temperature=0`, `top_p=1`, `thinking_level=high`）：
1. **隔离工作目录**：将 `eval/fixtures/<case_id>/` 复制到独立任务目录，限定 Agent 仅可写该输出目录。
2. **严守各臂上下文边界**：`A` 臂仅 `SYSTEM_PROMPT.md`；`B` 臂常驻 `skill_001@2` 全文；`C` 臂仅挂 `routing.md`（严禁提示词暗示 `skill_001`），观测是否实际加载；`C'` 臂路由命中时返回占位文本。
3. **Agent 交 `claim.json` → `check_claim.py` 判答案 → `record_run.py` 记账**：Agent 交付含逐科目 `accounts`/`diffs` 的 `claim.json`（schema 见执行方案 v3.1 §1.1），`check_claim.py` 与 oracle 比对产出 `recon_report.json`；`record_run.py --checker check_claim.py --expect rc0` 取真实 `validator_rc`。**`check_recon.py` 退回题库自检位，不再验 Agent 答案**——它只读两份 CSV 自己算，不读 Agent 产出，用它则五臂必然同分。提取真实 `steps`/`usage.total_tokens`/响应 `model` 字段记账。同时写 `integrity.json`（人工观察，不进台账）。

#### Step 4：补跑尾探针（`end_probe`）并闭合 `RUN.probes.json`

```bash
EPG_API_KEY="<from-outer-credential-store>" \
EPG_API_BASE="<scnet-endpoint>" \
EPG_MODEL="SCNet-Max" \
python3 eval/validators/probe_temperature.py --execute --receipt-out eval/probe_receipt_end.json
```

严格按 `第五波_限制说明与探针字段映射.md` §2.2–§2.3 将 `entries[role="end_probe"]` 的 `model_observed`、`ts` 与 `probe_receipt_end.json` 整文件 SHA-256 填入 `eval/RUN.probes.json` 的 `end` 对象，置 `status = "complete"`，并运行 `seal_run.validate_probes` 确认 PASS。

#### Step 5：唯一出数口结算、生产隔离复验与 Holdout 退役补池

```bash
# 1. 导出第五波三臂与两项消融权威报告（--as-of 为必填参数，不再手工维护 ablation_R/C.md）
python3 eval/validators/derive_metrics.py \
  --log logs/skill_events.jsonl \
  --mode eval \
  --round R-20261127-01 \
  --as-of 2026-11-28

# 2. 验证生产口径未被实验行污染（as-of 2026-11-27 应仍为 03b73e41…）
python3 eval/validators/derive_metrics.py \
  --log logs/skill_events.jsonl \
  --window 28d --class all --as-of 2026-11-27 | shasum -a 256
```

- 将 `--mode eval` 原始输出块**原样粘贴**至复盘报告，并**强制同屏附带 §7.2 的六条限制说明**。
- 本轮结束后，本轮消耗的 `HLD-01`～`HLD-10` 作废；`HLD-11`/`HLD-12` 未消耗，保留可复用。后续轮次从 `candidate.md` 补池并重封新 `RUN.lock`。

---

## 7. 通道排障、强制报告限制与 v2.2 演进路线图

### 7.1 运维排障指南：SCNet MCP 断流与环境变量冲突

| 故障现象 | 真实根因 | 标准排障与恢复 SOP |
| :--- | :--- | :--- |
| 报 `Node.js environment variables are disabled` | 宿主环境带有 `NODE_OPTIONS`，拉起打包版 Electron（`计算服务.app` v4.2.1）CLI 时触发安全熔断 | 1. 区分 `scnet-app` MCP 层断连与底层 CLI 状态；<br>2. 外层调用边界用 `env -u NODE_OPTIONS` 清理后查 `status`；<br>3. 先核验产物哈希再决定是否补跑，严禁盲目重跑破坏性步骤。 |
| `app.agent.mcp` 周期性 `WARN`（约每 4m33s）及凭据刷新失败 | 长耗时多步骤任务期间 MCP 心跳/凭据刷新超时导致流式断流 | 1. 将大波次任务拆分为原子幂等子交付；<br>2. 断流后先执行只读复核（`run_tests.py`、`pool_check.py`、`shasum`），再增量补做。 |

### 7.2 第五波及后续报告强制附带的六条限制说明（不可删改）

1. **限制 1 · `T=0` 未证实确定性**：两次 `T=0` 实测返回不同内容（489 字符 vs 2 字符）。任何单轮差值均含未受控采样噪声；**`non_inferior=true` 只能标为 `conditional`，不得计入正式通过项**。
2. **限制 2 · 浮动别名不可事前冻结权重**：`SCNet-Max@2026-11-27` 仅为跑日标记，无法检出服务端静默热更权重。
3. **限制 3 · 工具快照仅覆盖 1/2 MCP 服务**：`Open-WebSearch` 返回 HTTP 404；目录合并哈希（`7807afd6…`）已将 `collection_gaps` 冻入锁中，本轮限定不调用该服务。
4. **限制 4 · 温度生效依赖外部探针**：`seal_run.py` 仅做 `float()` 校验，本轮由外部回执 `c86959a0…` 背书，锁 `note` 已指向该哈希。
5. **限制 5 · Holdout 跨轮复用暂无机器执行器**：当前 `exp_meta` 无 `pool` 字段，本轮靠人工核对（机器检测排入 v2.2-3）。
6. **限制 6 · 题库偏易的天花板效应约束**：三池 36 题中 32 `PASS` / 4 `TOLERANCE`。若三臂接近全过，必须判 `INSUFFICIENT`（题面不区分），严禁解读为「技能无用」。

### 7.3 EPG v2.2 演进路线图与解封前置检查单（Backlog）

> [!NOTE]
> `eval/RUN.lock` 已封为 `444`。除开跑前必需的 `record_run.py` 两处微修（不触碰锁字段）外，以下涉及锁结构与框架演进的 5 项均须在**第五波完结、`--unseal` 归档旧锁之后**统一实施：

| 编号 | 模块与位置 | 缺陷定性 | v2.2 标准修法与验收判据 |
| :---: | :--- | :--- | :--- |
| **v2.2-1** | `seal_run.py:290-302` | `--thinking-level ""` 显式空串静默继承锁内旧档位 | 区分 `None` 与 `""`；显式空串在锁已有值时抛 `SealError`，补强夹具断言。 |
| **v2.2-2** | `seal_run.py` / `RUN.lock` | `RUN.lock` 缺 `round_id`，轮→锁缺少第三方锚点 | `round_id` 进 `FIELDS` 落盘，强制三处一致，兼容历史旧锁告警放行。 |
| **v2.2-3** | `record_run.py` + `run_arms.py` + `derive_metrics.py` | `exp_meta` 缺 `pool` 键，跨轮复用 holdout 无机器拦截；`manual_override` 尚未升为顶层键 | 增必填 `--pool {dev,holdout,candidate}` 写入 `exp_meta.pool`，跨轮复用 holdout 判 `exit 3`；将 `manual_override` 升为顶层布尔键并纳入 Q3。 |
| **v2.2-4** | `probe/` 探针集 | 探针覆盖率仅 `1/6`（缺 `P-02`～`P-06`） | 补齐 `P-02`～`P-06` 探针定义与输入夹具，实现 C1–C6 全声明覆盖。 |
| **v2.2-5** | 文档与双轨清理 | 镜像根目录残留旧副本；`EPG_v2_1_规范.md:142` 笔误；`ai_v4_3.md` 两处勘误与 `mva/` 12 处正则缺陷 | 清理旧副本、修正笔误；重启 MVA 轨前先修 `ai_v4_3.md` 的 $1-\mathrm{FPR}$ 上界标注与消融 0 归因句，并将 `mva/` 升级至语法树/内核级检查。 |

---

## 附录：常用工程核验命令速查卡（Quick Command Cheat Sheet）

```bash
# 1. 全量离线单元测试（期望：174 passed, exit 0）
PYTHONDONTWRITEBYTECODE=1 python3 eval/validators/tests/run_tests.py

# 2. L4 注册表 I1–I6 一致性与真实文件哈希核验（期望：CHECK PASS, exit 0）
PYTHONDONTWRITEBYTECODE=1 python3 eval/validators/registry_sync.py --check

# 3. 三池题库容量、场景覆盖、反例数与跨池零重叠校验（期望：CHECK PASS, exit 0）
PYTHONDONTWRITEBYTECODE=1 python3 eval/validators/pool_check.py

# 4. P-01 双表勾稽验收器正例自证（子目录内运行，不在仓库根目录留脏文件）
(cd probe/P-01 && PYTHONDONTWRITEBYTECODE=1 python3 ../../eval/validators/check_recon.py --input input --expect rc0)

# 5. RUN.probes.json 契约与回执 SHA-256 三项一致性核验
PYTHONDONTWRITEBYTECODE=1 python3 -c '
import sys, json, hashlib, pathlib
sys.path.insert(0, "eval/validators"); import seal_run
p = pathlib.Path("eval/RUN.probes.json"); r = pathlib.Path("eval/probe_receipt.json")
assert seal_run.validate_probes(p) is None
d, rec = json.loads(p.read_text()), json.loads(r.read_text())
e = next(x for x in rec["entries"] if x["role"] == "start_probe")
assert d["start"]["receipt_sha256"] == hashlib.sha256(r.read_bytes()).hexdigest()
assert (d["start"]["model_observed"], d["start"]["ts"]) == (e["model_observed"], e["ts"])
print("PROBES CONTRACT & RECEIPT INTEGRITY: PASS")
'

# 6. 生产纵向指标重算（日常 28 天窗口）
PYTHONDONTWRITEBYTECODE=1 python3 eval/validators/derive_metrics.py --log logs/skill_events.jsonl --window 28d --class all --as-of 2026-11-28

# 7. 第五波三臂与两项消融唯一出数口（待 50 次真实运行记账完成后执行；--as-of 必填）
PYTHONDONTWRITEBYTECODE=1 python3 eval/validators/derive_metrics.py --log logs/skill_events.jsonl --mode eval --round R-20261127-01 --as-of 2026-11-28
```