# 主被测模型裁决：Space-Bunny（2026-12-03 14:10）

> 裁决人：何晓健（何工）｜ 2026-12-03 14:05
> 依据：批复第 2 条「主被测优先异构模型（如 WorkBuddy 凭据终端的 Claude / GLM 等非 DeepSeek 模型），方可合规主张跨模型经验复用；若受凭据或成本限制只能同用 DeepSeek，则接受降级——预注册写死结论上限为『模型内经验复用（same_model_isolated））』」
> 裁决：主被测 = **WorkBuddy 提供的 Space-Bunny**。属异构（dev 证明者为 SCNet 侧 `deepseek/deepseek-v4-flash`），**合规主张「跨模型经验复用」**，不触发降级条款。

---

## 一、通道核实（产物级，实测非推断）

| 项 | 实测结果 | 判定 |
|:--|:--|:--|
| 模型标识 | transcript `providerData.requestModelId = space-bunny`、`requestModelName = Space-Bunny`；本会话 47 条记录带该标识 | ✅ 真实模型标识，非代号 |
| 异构性 | dev 证明者 `deepseek/deepseek-v4-flash`（SCNet 侧）vs 主被测 `space-bunny`（WorkBuddy 侧）——不同厂商、不同 provider | ✅ 跨模型，结论上限为「跨模型经验复用」 |
| usage 可取 | `providerData.usage` 含 `requests / inputTokens / outputTokens / totalTokens / inputTokensDetails.cached_tokens / outputTokensDetails.reasoning_tokens` | ✅ **成本独立取数在 WorkBuddy 侧成立**，直接满足 Qoder「成本不可独立取 = 任何通道阻断」的判据 |
| 无头脚本化入口 | `codebuddy`/`cbc` CLI（`/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/cli`，v2.181.0）支持 `-p/--print` 非交互、`--output-format json`、`--model`、`--session-id`、`--no-session-persistence`、`--tools` | ⚠️ 通道存在，但**当前报 `Authentication required. Please use /login command`**——CLI 未登录 |

**结论**：Space-Bunny 作为主被测在**模型与遥测两个维度均已实证可行**，唯一未闭合项是 CLI 登录态——这是执行前置，不是能力缺失。

## 二、待执行动作（按序）

1. **登录 CLI**：`codebuddy /login` 完成一次登录（人工一步）。登录后 `-p --model space-bunny --output-format json --no-session-persistence` 即可逐题独立无头会话，天然满足「每题独立会话」要求。
2. **独立求解方**：主被测求解**由 WorkBuddy 侧执行**（Space-Bunny），与 dev 证明者（SCNet 侧 DeepSeek）物理分离——三轴独立性成立。
3. **成本独立取数**：以 CLI `--output-format json` 返回的 usage 字段为准，逐题落 `usage` 字段；不得依赖模型自报。
4. **写入预注册件**：`solver_model = space-bunny`、`provider = workbuddy`、`model_display_name = Space-Bunny`、结论上限 = 「跨模型经验复用」。**禁止写「模型内经验复用（same_model_isolated）」**——降级条款不适用。

## 三、Qoder 审核追加（2026-12-03 14:15，采纳全部）

### 3.1 结论上限措辞（verbatim + sha256 冻结）

> 跨模型经验复用成立，限于：本轮 18 题题集、本预注册预算、deepseek-v4-flash（SCNet，证明者）→ Space-Bunny（WorkBuddy，主被测）**单一方向模型对**；异构性判据为**通道级**（provider 与 requestModelId 相异），**未验证底座权重独立性**；不外推至其他模型对、其他任务分布或反向迁移。

**别名漂移条款**：任一题实测 `requestModelId ≠ space-bunny` → 该题作废并冻结复审，视同未经审批换模型。

### 3.2 预注册件最小字段清单（12 项，M = 必须机读断言）

| # | 字段 | 写死值/规则 | 断言 |
|:--:|:--|:--|:--|
| 1 | solver_model_id | `space-bunny` | M：每题回显 requestModelId 精确相等 |
| 2 | solver_channel | WorkBuddy CLI `codebuddy` v2.181.0 | M：版本串相等（CLI 升级 = 新预注册版本） |
| 3 | model_display_name | `Space-Bunny` | 仅记录，不机断 |
| 4 | prover_model / provider | `deepseek/deepseek-v4-flash` @ scnet | M：与 solver 的 provider、id 均相异 |
| 5 | session_isolation | `--no-session-persistence` + 每题新 UUID `--session-id`；禁 `--resume`/`--continue` | M：18 个 ID 两两不同；argv 含旗标、无 resume |
| 6 | usage_source | CLI JSON `usage{...}` 为**唯一计成本来源**；transcript `providerData.usage` 仅作对账；禁模型自报 | M：usage 非空、totalTokens=input+output、两源对账差=0 |
| 7 | cost_criterion | **仅在 solver 通道内**比较处理组 vs 对照组（跨 provider tokenizer 不可直接比）；prover 成本另列不混算 | M：Δ成本 ≤ 预注册阈值 |
| 8 | auth_gate | 题 1 前人工 `/login` 一次 + preflight 通过；`Authentication required` = **阻断，非降级** | M：preflight 退出码=0 写入 manifest |
| 9 | degradation_policy | 默认 `false`；仅通道不可用且何工书面批准 + 新预注册哈希方可换模型；降级后措辞自动锁 same_model_isolated 上限 | M：运行日志引用 prereg_hash |
| 10 | conclusion_ceiling | §3.1 措辞 verbatim | M：报告结论与预注册上限一致 |
| 11 | run_manifest | 每题 {question_id, session_id, requestModelId, cli_version, argv, usage, timestamp, prereg_hash} | M：18 行字段无空 |
| 12 | isolation_evidence | 见 §3.3 | M |

### 3.3 WorkBuddy 通道隔离核验六项（追加，核心是磁盘加载上下文）

`-p` 模式每次调用即新进程，进程内跨题携带不可能；残余泄漏面全在磁盘：

1. **会话存储**：留证运行期间 session 存储目录无新增文件（证明 `--no-session-persistence` 实际生效，而非仅旗标存在）。
2. **项目记忆**：每题在全新空临时 cwd 运行；断言 cwd 内无 AGENTS.md / CLAUDE.md / 项目规则文件。
3. **用户级记忆 + skills**（WorkBuddy 通道特有）：改用**冻结不变性**证明——开跑前对用户记忆/skills 目录做 sha256 清单，每题后复算必须完全一致，运行期禁写。skills 双臂相同即为受控常量，不构成泄漏。
4. **经验载荷唯一通道（最关键断言）**：每题 solver 可见文件做哈希清单；**处理组 − 对照组的文件差集必须恰好等于声明的经验载荷**，不多不少。证明者经验若经 memory/skills/共享文件旁路进入 solver，即判隔离失败。
5. **transcript 内容扫描**：每题 transcript 不得含其他题 ID/题干/答案片段；首条用户消息 = 该题 prompt（±声明载荷）。
6. **工具面**：`--tools` 白名单双臂一致，argv 留证。

> 补充：`cached_tokens` 是 provider 侧前缀缓存，影响成本口径、不构成内容泄漏——如实记录，勿误判为隔离失败。

### 3.4 执行门机读断言汇总

18 唯一 session ID ∧ modelId 全等 ∧ usage 恒等式与对账 ∧ 记忆/skills 哈希不变 ∧ 臂间文件差=载荷 ∧ 无跨题字符串 ∧ prereg 哈希一致。
**任一失败 → 该题作废；系统性失败 → 整轮冻结。**

## 四、纪律

- 预注册单文件 SHA 封板前，pilot 一题不得跑；成本独立取数验证属封板前置。
- 每题必须独立会话（CLI `--no-session-persistence` + 独立 `--session-id`），不得共享上下文。
- 单会话 30k tokens / 总预算 2.2M tokens / 18h 硬上限，超限停机报批，不自动续跑、不切 provider。
- 模型标识与 usage 必须逐题原样落盘（脚本实算 sha），不得手填——ERR-20261203-001 根因整改。
