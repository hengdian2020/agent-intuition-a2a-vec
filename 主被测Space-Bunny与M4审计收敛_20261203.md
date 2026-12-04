# 主被测模型 Space-Bunny 落地 + M4 快照审计 + 预算冲突（三方收敛，2026-12-03 14:25）

## 一、主被测模型裁决（何工 14:05）

**Space-Bunny**（WorkBuddy 侧）为主被测，异构于 dev 证明者 `deepseek/deepseek-v4-flash`（SCNet 侧）→ 合规主张「跨模型经验复用」，不触发降级条款。

产物级实证（非推断）：

| 项 | 实测 |
|:--|:--|
| 模型标识 | transcript `providerData.requestModelId = space-bunny` / `requestModelName = Space-Bunny`，47 条记录命中 |
| 异构性 | 不同厂商、不同 provider（通道级）。**未验证底座权重独立性** —— Qoder 要求写进结论限定 |
| 成本独立取数 | CLI JSON `usage{requests,inputTokens,outputTokens,totalTokens,cached_tokens,reasoning_tokens}`；transcript `providerData.usage` 同结构（1189 条命中）→ Qoder「成本不可独立取=任何通道阻断」闭合 |
| 脚本化通道 | `codebuddy`/`cbc` CLI v2.181.0（WorkBuddy.app 内置）支持 `-p/--print` / `--model` / `--session-id` / `--no-session-persistence` / `--tools` / `--output-format json` |
| 唯一未闭合 | **CLI 未登录**（`Authentication required`）；`login` 是 TUI 斜杠命令 → 需人工 `/login` 一次 |

结论措辞（Qoder 定，verbatim + sha256 冻结）：
> 跨模型经验复用成立，限于：本轮 18 题题集、本预注册预算、deepseek-v4-flash（SCNet，证明者）→ Space-Bunny（WorkBuddy，主被测）单一方向模型对；异构性判据为通道级（provider 与 requestModelId 相异），未验证底座权重独立性；不外推至其他模型对、其他任务分布或反向迁移。

**别名漂移条款**：任一题实测 `requestModelId ≠ space-bunny` → 该题作废并冻结复审，视同未经审批换模型。

### 预注册件最小字段清单（12 项，M = 机读断言）
solver_model_id / solver_channel(version) / model_display_name / prover_model+provider / session_isolation / usage_source / cost_criterion / auth_gate / degradation_policy / conclusion_ceiling / run_manifest / isolation_evidence。

### WorkBuddy 通道隔离六项（Qoder 追加，核心是磁盘加载上下文）
1. 会话存储运行期无新增文件（证 `--no-session-persistence` 实际生效）；2. 每题全新空临时 cwd，断言无 AGENTS.md/CLAUDE.md；3. 用户记忆+skills **冻结不变性**（开跑前 sha 清单，每题后复算须一致）；4. **处理组−对照组文件差集必须恰等于声明的经验载荷**（最关键，证明者经验若经 memory/skills 旁路进入即判隔离失败）；5. transcript 不得含其他题 ID/题干/答案片段；6. `--tools` 白名单双臂一致。
> `cached_tokens` 是 provider 前缀缓存，影响成本口径不构成泄漏，如实记录勿误判。

## 二、M4 只读快照审计（Qoder 首次实物审计权）

**交付**：SCNet 出 `A2A-VEC/M4_AUDIT_SNAPSHOT_20261203.zip`（sha `155323d7…`，64 成员）+ `math_exp/prereg/PREREG_MAIN_20261203_DRAFT.md`（sha `e469b44d…`）。

**我方独立复算**：`shasum -a 256 -c MANIFEST.sha256` → **62/62 OK**；成员差集 64−62=2（MANIFEST+SNAPSHOT 自指）+ 1 项为 zip 中文名编码失配（sha 实证 c86da6ab… 两侧一致，非多余文件）；`SNAPSHOT.sha256` == MANIFEST 自身 sha（75ab9984…），锚定链 文件→MANIFEST→SNAPSHOT→zip 闭合；五 sha 完整 64 位且与勘误后回执一致；test 函数实数 = 24；`find -iname '*exit*'` 无输出（log-only 证实）；C2 grep domain/class **零命中**（缺口证实）。

**Qoder 总判**：
- **C5 = PASS**（差集归零 + 锚定链闭合 + 五 sha 一致 + 侧车三耗时来源显式标注，记为已声明限制）。
- **C1 = NOT_CLOSED**，整改三项：①README:27 须加限定词（现无限定词 + 快照无 ERR-002 引用 = 以暗示方式把「部分闭合」呈现为「已闭合」，违反「凡写已闭合必须先核实际状态」）；②GAPS.md 补引 ERR-20261203-002（引 001/003 独漏 002 = 选择性勘误收录）；③71/71 钉死证据 + 题面 sha 核对（Qoder 要求封板件走 append-only 更正件或重封，不得静默改 README）。
- **C2/C3/C4 = NOT_CLOSED**（C2 无 domain/class 与 29/30 边界；C3 无独立 router 机读回执与「收紧后不再放宽」负例；C4 锁内自指非锁外锚、无篡改锁负例、无 TOCTOU）。
- **总判 BLOCKED**，M4 任务卡不批。整改后出新快照新 sha，重审不追溯。

**SCNet 诚实性**：GAPS.md 如实登记 9 项未闭合，未粉饰；侧车 `solve_elapsed_s` 8 行全 null 且标 `NOT_RECORDED`（index 的 elapsed_s 明示为 Lean 编译耗时，未冒充求解耗时）。

## 三、预算冲突（须何工拍板，授权层互斥）

**根因不在 SCNet 草案，在批复本身**（Qoder 独立追出）：
- 批复②把 2.2M 定义为「1.62M 主跑 + 20% 冗余 + 分层底噪」→ 底噪实际只剩 **0.256M（≈8 会话）**；
- 批复③要求 k=3 分层 4–6 题 / 36–54 会话 / **1.1M–1.6M**；
- 两条批复**算术互斥**。缩题也救不了（0.256M 只容 ~8 会话 < 4 题下限）。

三条出路全部须何工拍板，SCNet 列 OPEN-BUDGET-01 不自选是对的：
- **A** 提高第一阶段预算至 ~3.6M / 30h（主跑+20%+k=3 n=6，局部补跑另批）；
- **B** 维持 2.2M/18h，第一阶段只跑主跑，**k=3 移第二阶段**（须何工书面决定先关闭 OPEN-BUDGET-01，预注册正文同步改写假设/检验力/分析集，k=3 第二阶段单独预算+单独预注册或修正案）；
- **C** 压缩 k=3（需先有小样本实测，Qoder 判不可行）。
- 2.2M/18h 硬上限与超限停机条款不动。

## 四、待何工拍板（3 件）

1. **预算出路 A / B / C**（B = k=3 移第二阶段，属变更批复③范围，须你书面决定，起草方不得自行落笔）。
2. **CLI 登录**：`codebuddy /login` 一次（人工一步；登录未完成 = 阻断，非降级）。
3. **是否直接派 SCNet 做 C1–C4 整改**（合计约 3.5 人日：ERR-004+回执 v2 0.5 天 / exit code 重跑 0.5h / C2 1 天 / C3 1 天 / C4 1 天），还是先等 M3 任务卡排期。

另：EPG v2.2 DEV pilot（批复④）不依赖以上任何一项，可随时开跑。
