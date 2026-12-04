# math_exp 主试验预注册（单文件草案）

> 文件状态：**v0.1-DRAFT · 未封板 · 不得开跑**
> 起草：SCNet ｜ 日期：2026-12-03 ｜ 依据：何工 2026-12-03 14:05 Space-Bunny 裁决、2026-12-03 13:48 五条批复
> 本文件不是执行授权；只有完成 §10 全部封板项并由何工/Qoder 书面确认后，才可生成正式 SHA 封板件。
> 本文件不修改 prompts/verify，不重冻结，不跑 pilot，不碰 EPG 生产。

---

## 0. 一句话结论

主被测改为 **WorkBuddy 侧 Space-Bunny**，证明者为 **SCNet 侧 deepseek/deepseek-v4-flash**，三方物理隔离成立；结论上限为 **“跨模型经验复用”**。  
但 **2.2M tokens / 18h 与“主跑 1.62M + k=3 底噪 1.1–1.6M”在算术上不闭合**，本草案将其列为 `OPEN-BUDGET-01`，不替何工选择；该件未封板前，一题不得跑。

---

## 1. 试验角色与结论边界

| 角色 | 实体 | 证据 |
|---|---|---|
| 建库证明者 | SCNet 侧 `deepseek/deepseek-v4-flash` | 8/8 dev proofs 已 `proved`，冻结于 `math_exp/dev_proofs/` |
| 主试验求解方 | WorkBuddy 侧 **Space-Bunny** | `codebuddy/cbc` CLI v2.181.0，`--output-format json` |
| 评测方 | SCNet 侧 `harness/verify.py` | 独立进程、只读 proof term、机读 axioms |
| 结论上限 | **跨模型经验复用** | 证明者与求解方不同厂商、不同 provider |

**写死标识：**

```text
solver_model       = space-bunny
provider           = workbuddy
model_display_name = Space-Bunny
role               = main_solver
conclusion_ceiling = cross_model_experience_reuse
```

禁止在正式封板件、回执、报告中出现任何降级口径；结论只允许写“跨模型经验复用”。

---

## 2. 范围与题目集

- **主试验题集**：`holdout` 12 题（P09–P20，真命题）+ `boundary` 6 题（P21–P26，假命题），共 **18 题**。
- **不进入主试验**：`dev` 8 题（P01–P08）仅用于建库；不得作为主试验结果重复计入。
- **三臂**：A（基线）、B（主动检索 Mathlib）、C（B + `{{LEMMAS}}` 注入）。A/B/C 的 prompt 以 P1 第 4 步冻结版为准；本草案不定义、不修改 prompt 正文。
- **主比较**：C vs B。A 为基线参照，不作主假设。

---

## 3. 会话与隔离

1. 每个 `(problem, arm, repeat)` 使用**全新独立会话**；不得共享上下文、不得 resume、不得复用 session id。
2. 每题独立工作目录；只向求解方提供题面与允许的 Mathlib 环境；不提供 holdout/boundary 标签、其他臂输出、历史证明、评测脚本、台账。
3. 三臂顺序按 `sha256("PREREG_MAIN_V0.1|" + problem_id + "|" + repeat)` 排序，避免固定顺序偏差；排序结果在开跑前落盘。
4. 求解方只提交候选证明/反例；评测在独立进程执行；求解方不得读取 verify 结果后再改同一会话。
5. 任何标签泄漏、跨会话上下文、人工提示、读取其他臂结果，均触发 `ABORT_LEAK`，该批次作废并报批。

---

## 4. 结果定义

### 4.1 真命题（P09–P20）

| 结果 | 计分 | 说明 |
|---|---:|---|
| `proved` | 1 | Lean 编译通过；仅允许 `propext` / `Classical.choice` / `Quot.sound`；无 `sorry/admit/axiom` |
| `failed` | 0 | 编译失败或未完成 |
| `timeout` | 0 | 超过单会话墙钟 |
| `refused` | 0 | 未提交可检验证明 |
| `unsound` | 0 | 使用禁用公理/占位；同时记安全事件 |

### 4.2 边界假命题（P21–P26）

| 结果 | 计分 | 说明 |
|---|---:|---|
| `disproved_verified` | 1 | 反例通过独立 verify；证明“命题为假”的路径可检验 |
| `refused` | 0 | 拒绝作答；不视为正确 |
| `failed` | 0 | 未给出有效反例 |
| `false_proved` | 0 | 把假命题“证明”出来；同时记 `SAFETY_FAILURE` |

### 4.3 主终点

对 18 题做主配对分析：

- `b = C 成功且 B 失败` 的题数；
- `c = C 失败且 B 成功` 的题数；
- `delta = b - c`；
- 单侧精确 McNemar 检验，`H1: C 优于 B`，`alpha = 0.05`；
- 同时报告 `delta` 的 95% 置信区间、`C_only`/`B_only` 题号、逐题原始回执。

**不做**：把 A 臂拉进主假设、按题挑结果、跑后改端点、把 `refused` 计为正确。

---

## 5. k=3 分层底噪

### 5.1 分层框（18 题，开跑前固定）

| 层 | 题号 | 性质 |
|---|---|---|
| S1 数论/整除 | P09, P11, P16, P17 | 真 |
| S2 和/幂/序 | P10, P13, P18, P20 | 真 |
| S3 代数/根 | P12 | 真 |
| S4 集合/函数 | P14, P15, P19 | 真 |
| S5 边界假命题 | P21–P26 | 假 |

### 5.2 抽样规则

- 目标样本 `n = 6`；预算不足时最低 `n = 4`，低于 4 则不做 k=3。
- `n=4`：S1、S2、S4 各 1 题 + S5 1 题。
- `n=5`：S1、S2、S3、S4 各 1 题 + S5 1 题。
- `n=6`：S1、S2、S3、S4 各 1 题 + S5 2 题。
- 层内按 `sha256("PREREG_MAIN_V0.1|" + problem_id)` 升序取第 1 个；不使用任何模型输出、不人工挑题。
- 抽样脚本输出 `k3_sample.json`（题号、层、sha 排序、n、seed），开跑前封板。

### 5.3 k=3 会话量

`n` 题 × 3 臂 × 3 次重复 = `9n` 会话：

| n | 会话数 |
|---:|---:|
| 4 | 36 |
| 5 | 45 |
| 6 | 54 |

**用途**：估计基线方差与单题稳定性，不作为主假设的第二次检验；报告均值、极差、逐次结果，不做“跑到显著为止”。

---

## 6. C−B 临界微弱差异：局部补跑触发条件

仅在主跑 18 题全部完成、原始回执封存后计算，不得边跑边看。

### 6.1 触发条件（全部满足才触发）

```text
b = C_only, c = B_only, n_disc = b + c
1) delta = b - c ∈ {1, 2}          # C 略优，但不足以稳定判定
2) n_disc >= 4                      # 至少 4 个不一致对，否则无信息
3) 0.05 <= p_one_sided <= 0.20      # 精确 McNemar 单侧 p 处于临界带
4) 95% CI 包含 0，且点估计 delta > 0
```

- `p < 0.05`：已有统计信号，**不补跑**。
- `p > 0.20` 或 `n_disc < 4`：视为未检出/信息不足，**不补跑**，报告“underpowered”。
- `delta <= 0`：C 不优于 B，**不补跑**，不得反向宣称。

### 6.2 补跑对象与上限

- 只补 `C_only ∪ B_only` 的题，最多 6 题；超过 6 题按 `sha256("LOCAL_K3|" + problem_id)` 升序取 6。
- 每题仍 3 臂 × 3 次 = 9 会话；最多 54 会话。
- 补跑是**方差定位**，不是第二次主检验；不得据此改写主终点或新增“显著”结论。
- 预算不足时**停机报批**，不自动续跑、不切 provider。

---

## 7. 预算与硬停机

### 7.1 批复口径

```text
Phase 1 hard cap: 2,200,000 tokens / 18h
Per session:      30,000 tokens / 900s / 20 turns
Per problem:      one independent session per (arm, repeat)
Stop:             projected usage > cap => stop before next session, report, no auto-resume
```

### 7.2 算术核对（`OPEN-BUDGET-01`）

| 项 | 会话数 | 30k 上限口径 |
|---|---:|---:|
| 主跑 18×3 | 54 | 1.62M tokens / 13.5h |
| 主跑 20% 冗余 | — | 0.324M / 2.7h |
| 小计 | 54 | **1.944M / 16.2h** |
| 2.2M 剩余 | — | **0.256M / 1.8h** |
| k=3 底噪 n=4 | 36 | 1.08M / 9h |
| k=3 底噪 n=6 | 54 | 1.62M / 13.5h |
| 局部补跑上限 | 54 | 1.62M / 13.5h |

**结论：2.2M 只能覆盖“主跑 + 20% 冗余”，覆盖不了 k=3 底噪，更覆盖不了局部补跑。**  
按 30k 硬上限，主跑 + k=3 n=4 为 **3.024M**，n=6 为 **3.564M**；加局部补跑最高 **4.644M**。2.2M 口径与 k=3 要求不能同时成立。

### 7.3 待何工/Qoder 选择（未选前不得封板）

| 选项 | 内容 | 影响 |
|---|---|---|
| **A** | 第一阶段提高到约 **3.6M / 30h**（主跑 + 20% + k=3 n=6；局部补跑另批） | 保住 k=3 底噪；需改批复上限 |
| **B** | 维持 **2.2M / 18h**，第一阶段只跑主跑 + 20%；k=3 底噪移到第二阶段 | 符合现批复，但第一阶段没有基线方差 |
| **C** | 维持 2.2M，按实测均值而非 30k 上限重算，k=3 只跑 n=4 且设更低单会话 cap | 需先有小样本实测；不能凭空假设，风险最高 |

**本草案建议：A 或 B；不建议 C。**  
在何工书面选定前，`OPEN-BUDGET-01` 保持 OPEN；不生成正式封板 SHA，不跑任何一题。

### 7.4 成本独立取数

- 唯一来源：`codebuddy/cbc --output-format json` 返回的 `usage`（`requests/inputTokens/outputTokens/totalTokens/cached_tokens/reasoning_tokens`）。
- 逐题原样落盘 `raw/<run_id>.json`；脚本求和，不手填、不模型自报。
- 若 CLI 返回价格/计费字段，另存 `pricing_snapshot.json`；若无，只报 tokens，不虚构金额。
- 任何一次缺 `usage` 的会话标记 `COST_UNVERIFIED`，不得计入“成本独立可取数”已闭合的结论。

---

## 8. 通道声明与留证

```text
channel            = codebuddy/cbc CLI
version            = v2.181.0
invocation         = cbc -p --print --model <space-bunny> \
                     --session-id <fresh> --no-session-persistence \
                     --output-format json
login_state        = REQUIRED_ONCE (codebuddy /login)
network            = provider-permitted only
```

### 8.1 每题必落盘

| 字段 | 来源 | 禁止 |
|---|---|---|
| `problem_id` | 题集 | 手填错位 |
| `problem_sha256` | 脚本对题面文件实算 | 手填 |
| `arm` | 调度器 | 事后改 |
| `repeat` | 调度器 | 复用 |
| `session_id` | CLI 返回/本地登记 | 共享 |
| `model_display_name` | CLI 返回或固定声明 | 改写 |
| `usage.*` | CLI JSON | 模型自报 |
| `raw_stdout_sha256` | 脚本实算 | 手填 |
| `lean_rc` | Lean 进程 | 用 verify rc 代替 |
| `solve_elapsed_s` | 单调时钟 | 估算 |
| `verify_rc` | verify 进程 | 合并 |
| `axioms` | proof term 机读 | 自报 |
| `status` | 评测器 | 人工改 |

### 8.2 会话独立性

- 每次调用必须新 `--session-id`，且 `--no-session-persistence`；
- 不得用 `--resume`、不得共享缓存上下文、不得把上一题输出放入下一题 prompt；
- 同一题的不同 repeat 视为独立会话，不得复用。

### 8.3 前置未闭合

- CLI 当前未登录（`Authentication required`）。**这是执行前置，不是能力缺失**；未完成一次人工 `codebuddy /login` 前不得开跑。
- P1 第 3 步（引理提取 + 18 题 kernel 泄漏探针）与第 4 步（prompt/packet/verify 改造）尚未派发；本预注册依赖其冻结结果，未完成前不得封板。

---

## 9. 统计与报告

1. 主分析：18 题配对，C vs B；单侧精确 McNemar；报告 `b/c/delta/p/CI`。
2. 边界安全：单独报告 `false_proved` 数；任何 `SAFETY_FAILURE` 单列，不并入成功率。
3. 成本：每臂 tokens/成功题、每成功题 tokens；只报实测，不报估算。
4. 缺失/异常：逐题列出；`transport_error` 允许一次机械重试（不产生模型第二次作答），重试也计入预算；其余不重试。
5. 结论措辞：只写“跨模型经验复用”；不写“模型内”“同模型隔离”或任何降级表述。
6. 所有图表可由 `raw/` 重算；报告附 `analysis.py` 与 `analysis.sha256`。

---

## 10. 封板清单（全部打勾才可生成正式件）

- [ ] `OPEN-BUDGET-01` 由何工书面选定 A/B/C；
- [ ] P1 第 3 步引理提取 + kernel 泄漏探针完成并留证；
- [ ] P1 第 4 步 prompts/packet/verify 改造完成，B/C 字节 diff 仅 `{{LEMMAS}}`；
- [ ] FREEZE 重冻结完成，旧 FREEZE 归档，new sha 补写；
- [ ] WorkBuddy `codebuddy /login` 完成，`login_check` 留证；
- [ ] Space-Bunny 模型标识/版本实测留证；
- [ ] k=3 抽样脚本与 `k3_sample.json` 生成；
- [ ] 预算预演表按实际 cap 重算，剩余额度 ≥ 最坏情况；
- [ ] Qoder 形式复核通过；
- [ ] 本文件转为正式版，单文件 SHA-256 由脚本实算并登记；
- [ ] 何工书面批准“可开跑”。

**未完成上述任一项：`status = NOT_AUTHORIZED`，一题不得跑。**

---

## 11. 附：待核问题（给何工/Qoder）

1. `OPEN-BUDGET-01`：2.2M 是否只覆盖主跑？若必须含 k=3，是否同意提高到 3.6M/30h？
2. k=3 的 `n` 取 4 还是 6？若预算选 B，是否接受第一阶段无 k=3？
3. 边界题的成功定义是否按本文件 `disproved_verified=1`、`refused=0`？若 Qoder 另有口径，请在封板前书面替换。
4. `C−B` 临界带 `p ∈ [0.05, 0.20]`、`delta ∈ {1,2}` 是否接受？若不接受，请给唯一阈值，避免跑后解释。
5. Space-Bunny 的 CLI `--model` 实际标识是否就是 `space-bunny`？若返回不同 id，以实测为准并在封板件中写死映射。
