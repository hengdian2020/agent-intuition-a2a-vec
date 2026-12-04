# M4 载体段与预算表（草案，未开跑）

- 状态：`DRAFT_PENDING_HE_BUDGET_SIGNOFF`
- 适用：何工已同意“按 dev 8 题 × 4 臂 × k=1 起草载体段与预算表”；**本文件只起草，不构成开跑授权**。
- 写入方式：载体批准后作为任务卡 §5 的 **append-only 增补件**；不改写 v5 冻结件、不重打包 v5 zip、不改 `MANIFEST`、不碰 `eval/RUN.lock`。
- 明确边界：未执行任何模型调用；未造正式题面；未建 `pattern_lib/`；未碰 holdout / candidate / golden_v22 / 生产台账。

## 1. 载体段（候选 A，第一小步）

### 1.1 载体定义

| 项 | 草案 |
|---|---|
| 载体 | 私有合成 repo（`repo_skeleton/`）＋项目约定（`CONVENTIONS.md`）＋候选模式卡（`candidate_pattern_cards/`） |
| 代码范围 | `svc_core/`、`svc_edge/`、`svc_batch/`，每包 4 个模块占位；无网络依赖、无真实数据 |
| 题目形态 | issue 文本 → 模型改 repo → 隐藏测试在 workspace 外只读运行 |
| 隐藏测试 | 由审计方持有，`check_code.py` 从外部只读目录装载；不进入模型可见 workspace |
| 模式库 | **未建**；G1.2 通过前不写 `pattern_lib/`，候选卡不得复制为库条目 |
| 题面 | **未造**；本文件只定义槽位、臂、预算与判读，不写具体 bug/issue/隐藏测试 |

### 1.2 题池与臂（仅草案，不是正式题数）

- dev：8 个槽位；holdout：**0**；boundary：**0**；k=1。
- 正式开跑前由何工确认“8 个 dev 槽位”是否作为首批；本文件不代替确认。
- 4 臂定义：

| 臂 | 0.2 硬规则 bundle | 候选卡 | 检索/投喂 | 用途 |
|---|---|---|---|---|
| `B` | 无 | 无 | 无 | 裸载体难度对照 |
| `A` | 有（冻结） | 无 | 无 | 0.2 硬规则单独效应 |
| `C` | 有（冻结） | 有（冻结） | 检索开 | 完整载体 |
| `C@retrieval_off` | 有（冻结） | 有（冻结） | 检索关/不投喂 | 控制“有卡但未检索”的工具面 |

- 总 session 数：`8 × 4 × 1 = 32`。
- 臂间只允许上述三项差异；repo、issue、隐藏测试、模型、超时、工具白名单必须相同。
- 同一槽位 4 臂使用同一 repo 快照与同一隐藏测试 sha；不得跨槽位共享 cwd、session 或输出。

### 1.3 0.2 硬规则层接线位置

> 目标：0.2 硬规则是**独立规则层**，不是经验复用证据；其读数不得混入 `C − B` 的经验效应。

| 接线点 | 草案 | 当前状态 |
|---|---|---|
| 规则源 | 冻结的 `hard_rule_bundle/`（由审计方提供；本派工未建） | `NOT_BUILT` |
| prompt 组装 | `run_arm.py` 在调用 CLI 前把规则 bundle 作为独立段落注入；`B` 不注入 | `INTERFACE_ONLY` |
| 运行清单 | `run_manifest.json` 增加 `hard_rule_mode`（`none`/`frozen`）、`hard_rule_bundle_sha256`、`hard_rule_injected` | `TO_WIRE` |
| 结果文件 | 单独 `rule_readout.json`：`rule_id`、`hit`、`conflict`、`refusal`、`evidence_ref` | `TO_WIRE` |
| 判读 | 只报告规则覆盖/冲突/拒绝；**不得**把 `rule_readout` 当作候选卡经验载荷，也不得用它解释 `C − B` | `FIXED_RULE` |
| 统计 | `C − B` 只使用 `check_code` 的 pass/fail 与 patch 指标；`rule_readout` 单列 | `FIXED_RULE` |

接线顺序（开跑前必须完成，否则 `M4_NOT_OPEN`）：

1. 审计方冻结 `hard_rule_bundle/`，计算目录 sha，写入 `run_manifest` 契约；
2. `run_arm.py` 增加 `--rule-bundle` 与 `--hard-rule-mode`，但**不改变** A6 已固定的 CLI 硬参数；
3. `B` 必须显式 `hard_rule_mode=none`；`A/C/C@retrieval_off` 必须 `hard_rule_mode=frozen`；
4. 同一槽位四臂的 `hard_rule_bundle_sha256` 必须一致（`B` 为 `NONE`）；
5. 先在 1 个空跑槽位验证注入段落不改变工具白名单与 session 隔离，再进入真实 8 槽位。

### 1.4 门禁与停止

- `G1.2`：3 张候选卡均需 ≥3 专有成分检索否证；未过 → 不建 `pattern_lib/`、不造正式题、不开跑。
- `G2`：B-only 探针须证明 B 的失手至少 3 例可归因于缺约定，而非读不懂代码；未过 → 不进全量。
- `G1.4′`：B 若主要因 import/类型/包结构失手，判载体不可用，回退修载体，不得把失败算作“缺模式”。
- `R1–R3`：仍只约束 EPG/A2A 的 M4 跑批路径；**本代码载体不自动满足 R1–R3，也不得用本载体结果替代 R1–R3 证据**。
- 任一 stop 条件触发：停在当前槽位，保留证据，不重试择优，不改卡补结果。

## 2. 预算表（具体硬上限）

### 2.1 计算口径

- 32 个 session；每个 session 是一次 `codebuddy` 调用；`k=1`，无自动重试。
- `usage` 从 CLI JSON 的 `result.usage` 读取：
  - `input_tokens`
  - `output_tokens`
  - `cache_read_input_tokens`
- **计费等效 token**定义为 `input_tokens + output_tokens`；`cache_read_input_tokens` 单独记录，不重复计入计费等效值。
- **观察 token 总量**定义为三项之和；用于硬停机，防止缓存读取把上下文放大。

### 2.2 硬上限

| 项目 | 单 session 硬上限 | 32 session 硬上限 | 超限动作 |
|---|---:|---:|---|
| `input_tokens` | 60,000 | 1,920,000 | 立即停止该 session；不重试 |
| `output_tokens` | 5,000 | 160,000 | 立即停止该 session；不重试 |
| `cache_read_input_tokens` | 60,000 | 1,920,000 | 立即停止该 session；不重试 |
| 观察 token 总量（三项和） | 125,000 | **4,000,000** | 全轮硬停 |
| 计费等效 token（input+output） | 65,000 | **2,080,000** | 全轮硬停 |
| 单 session 墙钟 | 180 s | — | `run_arm.py --timeout 180` 终止；记 `timeout` |
| 全轮墙钟 | — | **7,200 s（120 min）** | 硬停；不延长 |
| 纯执行墙钟估算 | — | 5,760 s（96 min） | 8×4×180 s；不含准备/复核 |
| 外部现金支出 | 0.00 USD | **0.00 USD** | 内部结算；若出现外部账单即停 |
| 自动重试 | 0 | 0 | 不允许；重试需新预算授权 |

### 2.3 计算式（可复算）

```text
session_count       = 8 × 4 × 1 = 32
input_total_cap     = 32 × 60,000 = 1,920,000
output_total_cap    = 32 × 5,000  = 160,000
cache_total_cap     = 32 × 60,000 = 1,920,000
observed_total_cap  = 32 × 125,000 = 4,000,000
billed_equiv_cap    = 32 × 65,000  = 2,080,000
execution_wall_sec  = 32 × 180 = 5,760 s = 96 min
full_wall_cap       = 7,200 s = 120 min
external_cost_cap   = 0.00 USD
```

### 2.4 硬停机执行顺序

1. 每 session 结束立即读取 `result.usage`；任一字段超单 session 上限 → 该 session `STOPPED_OVER_BUDGET`，不重试。
2. 每 session 结束累加观察总量与计费等效值；任一项超全轮上限 → 立即停全轮，不启动下一 session。
3. 墙钟从第一个 session 启动计时；达到 7,200 s → 终止后续，保留已完成证据。
4. 外部现金支出非 0 → 停全轮，交何工裁决；不得以内部预算抵扣外部费用。
5. 任一次 `requestModelId != space-bunny`、`argv` 含 `--session-id`、skills/memory sha 变化、测试目录非只读 → 该 session `INVALID`，按 stop 条件处理，不重试。

### 2.5 预算未覆盖项

- 第二阶段的 `k=3`（若何工另行批准）不在本表；需单独预算。
- 正式 holdout、boundary、补充题、人工复核工时不在本表；本表只覆盖 8 dev × 4 臂 × k=1。
- 0.2 硬规则 bundle 的制作、候选卡检索否证、G2 探针执行工时不在 token 预算内，但属于开跑前置成本，需另行登记。

## 3. 开跑前检查清单（全部为 YES 才可申请授权）

- [ ] G1.2：3 张卡均有 ≥3 专有成分检索否证记录，且未命中同构约束串（或已记录差异）。
- [ ] G2：B-only 探针达到“≥3 例可归因于缺约定”的继续条件，或何工明确豁免。
- [ ] G1.4′：B 的失败不是主要来自读不懂代码/import/包结构。
- [ ] 8 个 dev 槽位、4 臂、k=1、hidden tests sha、repo 快照 sha 已冻结。
- [ ] `hard_rule_bundle/` 已冻结并计算 sha；`B` 的 `hard_rule_mode=none` 已在清单中体现。
- [ ] `run_arm.py` 的 CLI 硬参数未变：`space-bunny`、`--output-format json`、`--tools Bash(<abs python> -m unittest:*),Read,Edit`、`--disallowedTools WebFetch WebSearch`、`--permission-mode dontAsk`、`--no-session-persistence`、无 `--session-id`。
- [ ] `sitecustomize.py` 在 `PYTHONPATH` 首位；禁网错误为 `NETWORK_BLOCKED_BY_EVAL_HARNESS`。
- [ ] `~/.workbuddy/skills` 与 `~/.workbuddy/memory` 的前后 sha 清单模板已就绪。
- [ ] `~/.codebuddy/logs/` 与 `~/.workbuddy/sessions/` 已列入差集排除；日志重定向未验证，不假设可重定向。
- [ ] 预算数字（2,080,000 计费等效 / 4,000,000 观察 / 7,200 s / 0.00 USD）经何工书面确认。
- [ ] 未触碰 holdout / candidate / golden_v22 / 生产台账 / `eval/RUN.lock` / v5 冻结件。
- [ ] 回执模板已包含“明确未做项”，且不出现任何 key、key 片段或长度。

## 4. 本草案明确未做

- 未调用 `codebuddy` 或任何模型；无真实 token、费用、墙钟读数。
- 未造正式题面、dev/holdout 题、隐藏测试。
- 未建 `pattern_lib/`；未把候选卡写入库。
- 未完成 G1.2 / G2；未宣布任何门通过。
- 未修改 M4 任务卡原文、v5 zip、`MANIFEST`、`RUN.lock`、生产台账、holdout/candidate/golden_v22。
- 未实现 0.2 硬规则 bundle；只写接线位置与判读口径。
