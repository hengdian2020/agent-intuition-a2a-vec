# AI直觉培养 (`A2A-VEC` + `EPG`)

**Auditable Semantic-Conflict Governance Sidecar over A2A, MCP & Latent/C2C Channels**  
*挂载于 Google A2A / MCP / 未来隐空间（C2C）通道之上的可审计语义冲突治理旁路层（纯 Python 3.9+ 标准库）*

[![Version](https://img.shields.io/badge/a2a__vec-v1.2.3-blue.svg)](https://pypi.org/project/a2a-vec/)
[![PyPI](https://img.shields.io/pypi/v/a2a-vec.svg)](https://pypi.org/project/a2a-vec/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/hengdian2020/agent-intuition-a2a-vec/actions/workflows/ci.yml/badge.svg)](https://github.com/hengdian2020/agent-intuition-a2a-vec/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/tests-483%2F483%20PASS-brightgreen.svg)](checks/test_v120_adversarial_secbench.py)
[![V22 Fixtures](https://img.shields.io/badge/v2.2%20fixtures-14%2F14%20OK-brightgreen.svg)](v2_2_fixtures/verify_v22_fixtures.py)
[![Audit](https://img.shields.io/badge/Qoder%20Blind%20Audit-PASS%20(S10--0)-brightgreen.svg)](S10_DeepSeek_96槽_v1.1.0空库冷启动_Qoder复审报告_20261221.md)

![A2A-VEC Governance Gate 30-Second Flow](assets/demo_flow.svg)

> **核心定位（不是传输层，而是可审计治理旁路层）**：Google A2A、MCP、ANP 解决“如何连接、调用工具、验证身份”；C2C（Cache-to-Cache）探索隐空间低延迟融合；**`A2A-VEC` 专注成为它们之上的确定性语义冲突闸门（Auditable Governance Sidecar）**——将四维标签（语义/认知/关系/动作）、轻量 SimHash 汉明检测、零 `eval` 前置条件门控、循环溢出（Cycle Overflow）拦截、首次冲突暂停与 SHA-256 哈希链审计台账打包为轻量零依赖 Python 库。

---

## 1. 项目愿景与核心奥义

大语言模型智能体（Agent）在重复执行复杂工程任务时，往往面临两难：
- **不注入经验（Arm A / 零技能基线）**：每次从零探索，Token 消耗高、步骤冗余；
- **全量灌入经验（Arm B / 全量注入）**：上下文膨胀、注意力稀释，且一旦某条经验过时或失效，会产生系统性负迁移与错用。

**「AI直觉培养」**致力于将 Agent 的经验复用从“黑盒提示词拼接”升级为**可验证、可追责、可自动熔断退出的 System-1 / System-2 在线路由治理中间件（`a2a_vec`）**：
1. **可验证（Verifiable）**：经验准入与状态变更必须绑定外部确定性校验器结果（`trusted_writer` + 外部 `validator_rc`），严禁模型自评自提升；所有状态迁移写入 SQLite 持久化与 SHA-256 哈希链审计账本。
2. **可追责（Accountable）**：严格 `(domain, task_class)` 精确匹配、重放去重 `(item_id, request_id)`、单调时间戳校验、`AMBIGUOUS_CORE` 安全回退，以及基于结构/AST 的 `compare_for_review()` 冲突分诊。
3. **可自动退出（Auto-Retiring）**：内置指数衰变 + TTL 过期拦截（`is_dead()` → `EXPIRED`）及 **`pause_on_first_conflict` 严模式**——一旦线上命中经验触发外部校验冲突，立即 `CORE → PAUSED` 熔断冻结，后续请求自动回退至 `SYSTEM2_FALLBACK`，防止错误直觉扩散。

### 1.1 项目边界（通用工具声明）

- **本项目是通用开源工具，不是任何机构/个人的内部系统**：与维护者、贡献者的本职工作无关，不绑定任何具体行业、公司或组织的业务流程。
- **不接收、不内置任何真实业务数据**：仓库、示例与夹具中不包含报价、客户、行程、合同、内部台账等组织内部资料；所有示例、夹具与实验数据均为**公开数据或合成数据**。
- 企业与团队若在内部使用，请在自有的私有库与隔离数据中部署；请勿将内部数据提交到本仓库。

---

## 2. 最新版本亮点：`a2a_vec v1.2.3`（内置 30 秒 A2A/MCP/C2C 多步复杂案例 + PyPI 一键安装）

- **30 秒真实多步复杂案例（`a2a-vec showcase`）**：安装后直接运行 `pip install a2a-vec && a2a-vec showcase`，零 API Key 即可端到端复现 4-Agent 生产发布多文件协同流水线（空库冷启动 3 轮多文件外部校验晋升 `CORE` → 合法 Google A2A 消息亚毫秒 `ALLOW_S1_BYPASS` → 同标签重叠窗口反例 `PRECONDITION_NOT_MET` 拦截 → C2C `opaque_digest` 元数据伪造拦截 → Cycle Overflow 自环与跨实例 SQLite 重入拦截 → 冲突暂停 + 不可信 MCP 自解冻硬拒绝 + 受控复核恢复）。

- **协议无关的 `ArtifactEnvelope` 与 `A2AGovernanceGate`（`a2a_vec/a2a_gate.py`）**：
  - 同时支持 **`text`**、**`structured_json`**（严格无 NaN/Inf）与面向未来隐空间/C2C 通道的 **`opaque_digest`**（将底层 KV Cache / Tensor 摘要与 `model_id` / `tensor_shape` / `dtype` 全量绑定计算规范 SHA-256，防止仅改元数据绕过校验）；
  - `ArtifactEnvelope.from_a2a_message()` 严格校验 `metadata` / `trace_ids` / `hop_count` / `declared_sha256`，畸形字段一律 **fail-closed 拒绝**（绝不静默置空）；
  - `A2AGovernanceGate` 支持 `require_declared_digest=True` 严模式与显式 `integrity_status`（`VERIFIED` / `UNVERIFIED` / `FAILED`），并将单任务重入计数 `max_task_reentries` 持久化至 SQLite（跨多实例与重启共享一致）；
- **A2ASecBench 对抗与并发压测套件（`checks/test_v120_adversarial_secbench.py`）**：全仓 **482 / 482 PASS** + **14 / 14 V22 OK**，GitHub CI 0 error / 0 warning。
- **独立可复算边界**：外部与 CI 复算请统一使用可移植清单 `RELEASE_MANIFEST_SHA256.txt`（仅相对路径，100% 可复算）；历史文件 `MANIFEST_SHA256_20261204.txt` 仅作为原生产机本地审计快照，不作为外部 clone 复算入口。
- **v1.1.0 新增两大核心治理能力（直击外部独立复测建议 01/02/03）**：
  1. **两阶段路由 —— 候选检索 + fail-closed 声明式前置条件门控（Precondition Guard）**：`propose(..., precondition=None)` 支持零 `eval` 白名单谓词（`required_fields` + `eq/ne/in/not_in/gt/ge/lt/le/intervals_touch`）；`route(..., context=None)` 独立返回 `candidate_retrieved` / `precondition_status`（`PASSED` / `FAILED` / `MISSING_CONTEXT` / `NOT_REQUIRED`）/ `missing_fields` / `failed_predicates`，未知谓词、类型不匹配与缺参一律 fail-closed 回退 System 2；
  2. **暂停后归因与受控复核恢复（`review_paused_item`）**：保留 `pause_on_first_conflict=True` 首次冲突止血底线，仅 `trusted_writer` 可按 `(item_id, review_id)` 幂等复核暂停条目——`EXPERIENCE_DEFECT`/`PRECONDITION_GAP` 永久 `REVOKED`，`EXECUTION_TRANSIENT` 仅回 `PROBATION` 重验晋升（禁直跳 `CORE`）且限 `max_resumes=2`；MCP 不可信侧调用 `experience_review_paused` 永久硬拒绝（`HOST_VERIFICATION_REQUIRED`）。
- **全仓测试**：**483 / 483 PASS**（`138 checks` + `345 a2a_vec/tests`）+ **14 / 14 V22 夹具 OK**。

---

## 3. 全阶段实证演进（S0 → S9）

所有阶段均坚持**第三方独立封闭盲审（Qoder 只读审计）**、**预注册锁（`RUN.lock`, mode `444`）**与**跨批不可比纪律**，绝不篡改数据或隐瞒负结果：

| 阶段 | 实验规模与模型 | 核心验证目标 | Qoder 独立盲审裁决 | 关键实证结果 |
|---|---|---|---|---|
| **S4** | 56 槽 / `space-bunny` | 基线接入与 E1 协议校准 | FAIL / REJECTED | 暴露路由与夹具基线问题，正式封板留证 |
| **S5-A / S5-B** | 80 槽 / `space-bunny` | 精简技能路由 + E1 翻盘 | **ELIGIBLE_PASS** 🏆 | S5-B 80/80 全满，`graduation_eligible=true`，E1 五规则全绿 |
| **S6-A-v2** | 200 槽 / 4 域（含 `config_audit` 盲留出） | 跨领域泛化 + 双层物理/轨迹隔离 | CONDITIONAL_PASS | 零越界隔离通过，建立四域评测基准 |
| **S7-B** | 600 槽 / `space-bunny` | 4 域扩容统计检验（n=30/域） | **CONDITIONAL_GRADUATED** | `ECE=0.0400`、`IA=98.86%`、`raw TCR +3.35%`、`C-A -2.33M tokens` |
| **S8 (`v1.0.0`)** | 72 槽 / `deepseek-v3.2` + `kimi-k2.5` | 跨模型迁移 + 自主 MCP 中间件 + 24 探针 ICR | **CONDITIONAL_APPROVED_V1** | 72/72 `rc=0`，`raw TCR +8.22% / +6.47%`；ICR 单测 `TP12/FP0/TN12/FN0` |
| **S9 (`v1.0.1`)** | 80 槽 / `deepseek-v3.2` | 真在线 A/B/C/D（提示前真调 `mw.route()` + 严模式熔断） | CONDITIONAL_PASS (93.75%, P0=0) | D vs B +14.53%、D vs A +9.09%（显著）；首个非空自然 `ICR = 1.0 (2/2)` |
| **S10-0 (`v1.1.0`)** | **96 槽 / `deepseek-v3.2` + Track 1 确定性基准** | **空库冷启动自学习 + 前置条件门控 + 受控复核恢复** | **PASS（零 P0 / 零 P1）** 🏆 | Track 1 排期矩阵 30/30 零误套用（vs D0 18 次）；S10-0 15 题盲测 D1 门控 bypass 0/9（vs D0 9/9）；四臂终答 24/24（天花板效应如实披露） |

---

## 4. S9 真在线 A/B/C/D 80 槽实测摘要（`deepseek-v3.2`）

> **统计边界声明**：S9 为单模型探索性实测（4 域 × 5 题 = 20 道唯一独立新题 × 4 臂 = 80 槽，混淆标签探针 n=2），用于验证真在线路由机制、熔断保护与方向稳健性；统计功效有限，以下同时给出 1,000 次 Paired Bootstrap 95% CI（`seed=42`）。

### 4.1 四臂总览与配对差值

| 臂 | 模式 | 通过数（通过率） | 总 Tokens | 总墙钟耗时（含路由） |
|---|---|---:|---:|---:|
| **A** | 无技能基线（Zero-Skill） | 19 / 20 (95.0%) | 967,228 | 691.48s |
| **B** | 全量技能注入（Full Injection） | 20 / 20 (100.0%) | 1,028,813 | 678.26s |
| **C** | 静态路由注入（Static Routing） | 19 / 20 (95.0%) | 885,282 | 581.39s |
| **D** | **真在线中间件（`mw.route()` + `pause_on_first_conflict=True`）** | **18 / 20 (90.0%)** | **879,280** | **624.53s** |

| 对比组 | Token 节省 TCR（Bootstrap 95% CI） | Tokens 差 | 墙钟耗时差（95% CI） | 通过率差 |
|---|---:|---:|---:|---:|
| **D vs B** | **+14.53%** `[+7.05%, +23.52%]`（显著 > 0） | -149,533 | -53.73s `[-292.07s, +173.36s]` | -10.0pp |
| **D vs A** | **+9.09%** `[+0.72%, +19.30%]`（显著 > 0） | -87,948 | -66.96s `[-327.66s, +138.18s]` | -5.0pp |
| **D vs C** | +0.68% `[-0.81%, +2.17%]`（**不显著**） | -6,002 | +43.13s `[-86.08s, +165.97s]` | -5.0pp（排除 `S6BC-04` 为 0.0pp，耗时差降至 +8.05s） |

### 4.2 真在线治理遥测与 LODO 稳健性

- **亚毫秒路由开销**：Arm D 100% 在构造 prompt 前调用 `mw.route()`，平均路由耗时 **`0.448 ms`**。
- **零混淆错用**：混淆标签探针错用率 **`0 / 2 (0.0%)`**（`S6BM-08` / `S6BO-08` 准确回退 `SYSTEM2_FALLBACK`）。
- **真实在线熔断闭环**：`S6BC-04/D` 命中技能后外部校验器 `check_code.py` 返回 `rc=1` → 立即触发 **`PAUSED_ON_CONFLICT`**（`CORE → PAUSED`，链长 30 条 SHA-256 验证通过）→ 后续 `S6BC-05..08/D` 自动回退 `SYSTEM2_FALLBACK`。
- **首次非空自然 ICR**：`natural_contradictions_d_vs_b = 2`（`S6BC-04`、`S6BC-07`），`compare_for_review()` 实时捕获 **`2 / 2`（`natural_icr = 1.0`）**，并与受控暂停探针（独立 SQLite 库）严格分表。
- **LODO 留一域敏感性**：剔除任意单域后，D 臂相对 A/B/C 的 Token 节省**全部为正**；非 `code_repair` 三域 D 臂通过率为 **15 / 15 (100.0%)**。

---

## 5. 快速上手与一键复现

### 5.1 30 秒上手 `a2a_vec v1.2.3`（PyPI 一键安装）

```bash
pip install a2a-vec

# 1. 运行 30 秒多步复杂 Google A2A + MCP + C2C 治理案例（6 步端到端）
a2a-vec showcase

# 2. 运行双后端一致性 Demo
a2a-vec demo

# 2. 校验内置 M3 基线锁
python3 -c "from pathlib import Path; import a2a_vec; from a2a_vec.m3.integrity import verify_baseline_registry; print(verify_baseline_registry(Path(a2a_vec.__file__).parent / 'BASELINE.lock'))"

# 3. 作为 Google A2A / C2C 治理旁路闸门接入（Python 示例）
python3 -c "
from pathlib import Path
from a2a_vec import ArtifactEnvelope, A2AGovernanceGate
from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware

mw = AutonomousExperienceMiddleware(Path('/tmp/gate_demo.sqlite'), pause_on_first_conflict=True)
gate = A2AGovernanceGate(mw, max_hops=8, max_task_reentries=3)
env = ArtifactEnvelope.from_a2a_message(
    {'role': 'agent', 'parts': [{'type': 'data', 'data': {'intervals': [[9, 11], [11, 13]]}}]},
    task_id='t-1', domain='studio_booking', task_class='occupied_hours',
)
print(gate.inspect_and_gate(env)['gate_action'])
"

# 4. 启动自主经验治理 MCP stdio 服务（开启首次冲突熔断严模式）
python3 -m a2a_vec.mcp_middleware --db /tmp/exp_governance.sqlite --pause-on-first-conflict
```

### 5.2 全仓单测与完整性校验

```bash
# 全仓回归与对抗压测套件（482/482 PASS）
python3 -m unittest discover -s checks -p "test_*.py"
python3 -m unittest discover -s a2a_vec/tests -p "test_*.py"

# V2.2 夹具一致性校验（14/14 VERIFIED OK）
python3 v2_2_fixtures/verify_v22_fixtures.py

# 跨主机可移植发布清单核验（外部全新 git clone 100% 可复算）
python3 -B gen_manifest_sha256.py --verify-portable RELEASE_MANIFEST_SHA256.txt
```

---

## 6. 仓库目录结构与核心文档索引

```text
.
├── a2a_vec/                                        # 核心 Python 包（v1.2.2）：中间件、A2A/C2C 治理闸门、哈希链、M3 指标
│   ├── a2a_gate.py                                 # ArtifactEnvelope 与 A2AGovernanceGate（text/JSON/opaque_digest + Cycle Overflow）
│   ├── mcp_middleware.py                           # 自主经验治理中间件 + MCP stdio 服务（含前置条件门控与受控复核恢复）
│   ├── triage.py                                   # compare_for_review() 结构/AST 冲突分诊
│   ├── hard_rule/                                  # M3 基线断言索引与锚点校验
│   └── tests/                                      # 核心单测套件（345 项）
├── checks/                                         # 独立不变量、回归与 A2ASecBench 对抗压测套件（137 项）
├── dist/                                           # v1.2.2 / v1.2.1 / v1.2.0 / v1.1.1 / v1.1.0 / v1.0.1 发行包与 RELEASE.sha256
├── A2A-VEC/                                        # 规范文档、S4–S10 执行 harness、只读封板锁（S7–S10_v2_RUN.lock）
├── .github/workflows/                              # GitHub Actions CI（482 单测 + V22 + 可移植清单）与自动 Release 发布
├── RELEASE_MANIFEST_SHA256.txt                     # 跨主机可移植 SHA-256 基线清单（仅相对路径）
├── v2_2_fixtures/                                  # V2.2 基准夹具与校验脚本
├── math_exp/                                       # 统计阈值推导、复算与巡检脚本
├── orchestration/ & ops/                           # 多智能体编排与运维配置
├── tri_agent_mcp.py                                # WorkBuddy / SCNet / Qoder 三端协同 MCP 服务
├── gen_manifest_sha256.py                          # Fail-closed SHA-256 基线生成与核验器
├── S9_真在线ABCD_80槽探索实测与v1.0.1结项报告_20261221.md
├── S9_DeepSeek_80槽_真在线ABCD_Qoder独立盲审报告_20261221.md
├── S0-S8_AI直觉培养_项目终局结项总报告_v1.0.0_20261219.md
├── AI直觉培养_项目全景图_S6封板_20261218.png          # S0–S6 项目全景信息图
└── AI直觉培养_项目全景演示_S6封板_20261218.html        # 交互式全景演示页面
```

---

## 7. Operating Envelope（适用边界声明 · 借鉴 S-Bus 拓扑划分）

> 范围声明：本项目仅作为**通用工具**提供，不绑定任何组织/个人的业务或真实数据（见 §1.1）。

为避免过度宣称，明示 `a2a_vec` 的设计边界与分层职责：

| 拓扑 / 维度 | 适用边界与机制保证 | 非目标 / 超界说明 |
|---|---|---|
| **Dedicated-Shard（单域/独立分片，推荐）** | 每个业务域或独立 Agent 群使用专属 SQLite 哈希链库；亚毫秒路由（~0.5–0.7ms）、100% 确定性前置条件门控与严格首次冲突暂停 | 适用绝大多数单机/边缘/单服务多 Agent 编排场景 |
| **Shared-Shard（多 Agent 并发共享同一库）** | 通过 SQLite `expected_head` 乐观锁 + 私有 replay draft + `_sync()` 保证**零静默覆盖、零半写入、零链损坏**，实例 B 实时感知实例 A 的 `PAUSED` 冻结 | 高吞吐分布式写冲突（>100 写/秒）需在上层引入分片路由或分布式事务协调器（如 S-Bus 类总线），SQLite 仅作单机强一致账本 |
| **Hard Gate vs Soft Gate 分层** | `a2a_vec` 仅负责**确定性硬门控**（白名单谓词、`expected_head`、Cycle Overflow、`pause_on_first_conflict`），100% 可复算可追责 | 不替代传输协议（A2A/MCP HTTP/OAuth/DID），不承担模型内神经软融合（如 C2C KV-Cache 投影器训练），仅通过 `opaque_digest` 对其产出提供外部治理锚定 |
| **不可信外部 A2A Peer 接入策略** | `A2AGovernanceGate` 默认 `require_declared_digest=False`（缺摘要时显式标注 `integrity_status="UNVERIFIED"` 便于本地可信管线调试）；面向不可信外部 peer 时，调用方须显式开启 **`require_declared_digest=True`** | 未开启严模式时，“无摘要”通道需由上层网关补齐签名/mTLS 校验 |
| **`hop_count` 与 `gate_reentries` 信任边界** | `gate_reentries` 为 SQLite 独立运行期辅助表，支持多实例与重启共享重入计数；`hop_count` 与 `trace_ids` 提供协议层循环溢出拦截 | `metadata.hop_count` 为调用方声明值，未与 artifact digest 绑定（防恶意 peer 虚报 0 需依赖上游传输层链路签章）；`gate_reentries` 不在事件哈希链内，不防御已获本机 SQLite 原始写权限的删表攻击 |

---

## 8. 多智能体治理架构与红线纪律

- **角色分工**：WorkBuddy（项目统筹）、Antigravity（方向审核与进度监管）、SCNet / DeepSeek / Kimi（编码与实测执行）、Qoder（第三方独立只读盲审）、Gemini `AI直觉`（里程碑决策审批）。
- **只读红线**：历史封板锁（`RUN.lock`、`S7_RUN.lock`、`S8_RUN.lock`、`S9_RUN.lock`，权限 `444`）、生产台账 `skill_events.jsonl` 与 v5 冻结件永不回溯修改。
- **凭据安全**：全仓零明文 API Key / Token；所有模型密钥仅通过进程环境变量注入，绝不落盘进仓库。
- **Git 审计纪律**：显式 `git add`、双 commit（源码/报告先于 `MANIFEST_SHA256_20261204.txt` 刷新）、禁止 `git add -A` / `amend` / `reset --hard`。
