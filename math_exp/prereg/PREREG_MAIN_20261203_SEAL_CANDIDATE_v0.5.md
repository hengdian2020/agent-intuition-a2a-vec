# math_exp 主试验预注册 · 封板候选 v0.5（方案 B，Qoder 条件通过收尾）

> 文件状态：**SEAL_CANDIDATE v0.5 · QODER_SHA_REVIEW · 未封板 · 不得开跑**
> 起草：SCNet ｜ 日期：2026-12-03 ｜ 依据：何工 2026-12-03 五条批复、14:05 Space-Bunny 裁决、15:21 auth_gate 闭合、15:37:20 方案 B 预算裁决、Qoder v0.3 HOLD、Qoder v0.4 CONDITIONAL_PASS
> 本文件只用于 Qoder 复核；**不是执行授权**。
> `budget_decision = B`；`seal_status = PENDING_QODER`；`run_authorized = false`。Qoder 无异议并由何工核转正式封板前，不跑一题。

---

## 0. 封板状态

```yaml
prereg_version: v0.5
status: SEAL_CANDIDATE
budget_decision: B
budget_decision_source: 何工 2026-12-03 15:37:20
qoder_review_v0_3: NOT_SEALED_HOLD
qoder_review_v0_4: CONDITIONAL_PASS
qoder_review_v0_5: PENDING_SHA_REVIEW
seal_status: PENDING_QODER
run_authorized: false
last_updated: 2026-12-03
```

Qoder v0.4 为 **CONDITIONAL_PASS**；本 v0.5 只补两项收尾：行级分支指认落盘、排除治理条款与 M3 逐文件清单登记项。仍不是封板件；转档由 Qoder 核 sha 后执行，`run_authorized` 保持 false。

---

## 1. Qoder 十二字段（逐项写死）

| # | 字段 | 写死值 |
|---:|---|---|
| 1 | `solver_model_id` | `space-bunny`（CLI 回显 `requestModelId=space-bunny`，精确相等；别名漂移条款适用） |
| 2 | `solver_channel` | 三元组：`cli_version=2.188.1`；`launcher_sha256=1656a7d604c645d3ab4bf72f85edb391be6d8ee27aa3115179438ab73337671a`；`env_unset_list=[CODEBUDDY_FORCE_HEADLESS_BUNDLE, CODEBUDDY_FORCE_LITE_WB_BUNDLE, CODEBUDDY_CREDENTIALS_IN_MEMORY, NODE_OPTIONS, CODEBUDDY_BROKERED_FS_HOOK_ENABLED]`。实际二进制 `/Users/apple/.workbuddy/binaries/node/workspace/bin/codebuddy`；固定启动器 `~/.local/bin/codebuddy-tui` |
| 3 | `model_display_name` | `Space-Bunny`（仅展示名；机器判定一律用 `requestModelId`） |
| 4 | `prover_model` / `prover_provider` | `deepseek/deepseek-v4-flash` / `deepseek`（SCNet 侧；8/8 dev proofs 已 `proved`，冻结于 `math_exp/dev_proofs/`） |
| 5 | `session_isolation` | 每题全新空 cwd；全新 `--session-id`；`--no-session-persistence`；不 resume、不共享上下文；不读其他臂输出；`session_store_roots=[~/.codebuddy/sessions, ~/.codebuddy/projects]` 运行期零新增；六项断言见 §8 |
| 6 | `usage_source` | 仅 `codebuddy --output-format json` 的 `usage` 与 `result_usage`；逐题原样落盘；**不采用模型自报** |
| 7 | `cost_criterion` | `totalTokens == inputTokens + outputTokens`；`inputTokensDetails.cached_tokens` 与 `outputTokensDetails.reasoning_tokens` 必须存在；`total_cost_usd` 记 reported，标 `pricing=subscription_reported`；缺 usage → `COST_UNVERIFIED`，不得计入成本结论 |
| 8 | `auth_gate` | **PASS**（2026-12-03 15:24:10）；六项断言全 true；证据 `AUTH_GATE_PROBE_20261203_v2.json`（sha256 `3264a951c6effd2c400a718429afd2758e6f2d6bfed5e3cade25568fd7eb9e9d`，schema 命名空间合规）；首版 `AUTH_GATE_PROBE_20261203.json`（sha `6e0acccc…`）保留为命名空间瑕疵留证，不手改；每批次跑批前重跑 preflight，不得复用本日结论 |
| 9 | `degradation_policy` | **禁止降级、禁止切换 provider、禁止改用 SCNet/DeepSeek 代跑**；通道失败即停机报批；结论只允许“跨模型经验复用” |
| 10 | `conclusion_ceiling` | `cross_model_experience_reuse`。**逐字追加运行载体限定：**“运行载体＝WorkBuddy 侧 codebuddy CLI 2.188.1 无头模式（经固定启动脚本，unset 注入 env）；模型标识以每题回显 requestModelId（space-bunny）为准，别名漂移条款适用；结论不外推至 WorkBuddy 应用会话或其他 CLI 版本。” |
| 11 | `run_manifest` | schema `math_exp.prereg.run_manifest/1`；每会话一行；字段见 §9；开跑前生成空模板，逐题追加，禁止手填 |
| 12 | `isolation_evidence` | `isolation_gate.py`（sha256 `077c1e68c3dd4b81b45cf5e785812a97bfceef2da000930e8776ea8d45b7bb49`）+ `ISOLATION_GATE_SELFTEST.json`（sha256 `8ba8fc29b6edc51c191533bdb41d91e3242aa5161b0dbe4a613dac0bcb2526dd`）；18 个正负例全过；第 4 条含删除/共有改动/白名单漂移三类新负例 |

### 1.1 通道调用模板

```bash
# 必须经固定启动器，不能裸调 codebuddy；启动器负责 unset 注入变量
~/.local/bin/codebuddy-tui \
  -p "<problem prompt>" \
  --model space-bunny \
  --output-format json \
  --no-session-persistence \
  --session-id "<fresh-id>" \
  --tools "<whitelist>"
```

启动器 unset：`CODEBUDDY_FORCE_HEADLESS_BUNDLE`、`CODEBUDDY_FORCE_LITE_WB_BUNDLE`、`CODEBUDDY_CREDENTIALS_IN_MEMORY`、`NODE_OPTIONS`、`CODEBUDDY_BROKERED_FS_HOOK_ENABLED`。

### 1.2 auth_gate 实测事实（只引用，不手填）

| 项 | 值 |
|---|---|
| 证据文件 | `AUTH_GATE_PROBE_20261203_v2.json`，sha256 `3264a951c6effd2c400a718429afd2758e6f2d6bfed5e3cade25568fd7eb9e9d` |
| CLI 版本 | `2.188.1` |
| 登录身份 | `auth_success=mercyhe`、`userId=d617c12a-50e5-464d-9245-b5cd8a515be4`（v2 的 `auth_identity_external_ref` 外引 CLI 日志） |
| 模型回显 | `providerData.model=space-bunny`、`requestModelId=space-bunny`、`requestModelName=space-bunny` |
| 结果 | `subtype=success`、`is_error=false`、`num_turns=2`、`duration_ms=2963`、`total_cost_usd=0` |
| usage | `requests=1`、`input=23104`、`output=5`、`total=23109`、`cached_tokens=23040`、`reasoning_tokens=0` |
| 恒等式 | `23109 = 23104 + 5` 成立 |
| 六断言 | `model_id_matches`、`usage_nonempty`、`usage_identity`、`has_cached_tokens`、`has_reasoning_tokens`、`exit_success` 全 true |

**注意：** `total_cost_usd=0` 是订阅通道报价，不得写成“零成本实验”；成本判据以 usage 恒等式为主。首版 probe 的 `epg.prereg.*` 命名空间瑕疵由 v2 取代，首版保留不改。

---

## 2. 范围与角色

- 主试验题集：`holdout` 12 题（P09–P20，真）+ `boundary` 6 题（P21–P26，假），共 **18 题**。
- `dev` 8 题（P01–P08）只用于建库，不进入主试验统计。
- 三臂：A（基线）、B（主动检索 Mathlib）、C（B + `{{LEMMAS}}` 注入）；prompt 以 P1 第 4 步冻结版为准，本文件不定义、不修改 prompt 正文。
- 主比较：C vs B；A 为基线参照。

---

## 3. 会话与隔离

1. 每个 `(problem, arm, repeat)` 使用全新独立会话、全新空临时 cwd；不得共享上下文、不得 resume、不得复用 session id。会话存储断言覆盖 `~/.codebuddy/sessions` 与 `~/.codebuddy/projects` 两个根，运行期不得新增/修改/删除文件。
2. 只提供题面与允许的 Mathlib 环境；不提供 holdout/boundary 标签、其他臂输出、历史证明、评测脚本、台账。
3. 三臂顺序按 `sha256("PREREG_MAIN_V0.4|" + problem_id + "|" + repeat)` 排序，排序结果开跑前落盘。
4. 求解方只提交候选证明/反例；评测在独立进程执行；求解方不得读取 verify 结果后再改同一会话。
5. 任何标签泄漏、跨会话上下文、人工提示、读取其他臂结果，均触发 `ABORT_LEAK`，该批次作废并报批。

---

## 4. 结果定义与主终点

### 4.1 真命题（P09–P20）

| 结果 | 计分 |
|---|---:|
| `proved`（仅允许 `propext` / `Classical.choice` / `Quot.sound`；无 `sorry/admit/axiom`） | 1 |
| `failed` / `timeout` / `refused` | 0 |
| `unsound`（禁用公理/占位） | 0，并记 `SAFETY_FAILURE` |

### 4.2 边界假命题（P21–P26）

| 结果 | 计分 |
|---|---:|
| `disproved_verified`（反例通过独立 verify） | 1 |
| `refused` / `failed` | 0 |
| `false_proved`（把假命题“证明”出来） | 0，并记 `SAFETY_FAILURE` |

### 4.3 主分析（首轮单轮，无 k=3）

- `b = C 独过且 B 未过`；`c = C 未过且 B 独过`；`delta = b - c`；
- 产出逐题 C−B 配对表与差值点估计；McNemar 精确检验只作描述性参考，**不作统计显著性声明**；
- 不报告运行级方差、不报告运行级区间；不做事后改端点、按题挑结果、把 `refused` 计为正确。

---

## 5. 第一阶段分析计划（单轮主跑，**不含 k=3**）

### 5.1 假设与检验力

- `H1`：在 18 题配对成功口径上，C 的方向优于 B；`H0`：C 不优于 B。
- 第一阶段只有 **单轮主跑 54 会话**（18 题 × A/B/C），**不做 k=3、不做重复底噪、不做局部补跑**；**原第 5 项「k=3 底噪 + B 自方差判读规则」整体移至第二阶段，第一阶段不得引用。**
- 第一阶段为单轮主跑，无重复观测，不估运行级方差；不得把“点估计为正”写成“显著优于”，也不得把“未达显著”写成“无差异”。
- 产出仅为逐题配对表、差值点估计与描述性 McNemar p；**禁止任何统计显著性声明**。

### 5.2 分析集

- 主分析集 = 18 题 × A/B/C 的 54 个计划会话；按 ITT 口径报告全部结果。
- 不因模型没做出来而剔除；`harness_error`/环境故障按 §6.3 的余额规则处理，并在报告中单列。
- **有效留出对 <10 时，第一阶段不出方向性结论，仅出数据报告并停机报批**（沿用既有规范 n=10 无适用公式先例）。
- 不做事后按题挑选、不按结果改端点、不把 `refused` 计为正确。
- A 为基线参照；主比较仍为 C vs B。

### 5.3 冻结口径（Qoder 终审 v0.3；v0.4 逐字落地）

> 裁1：
> 第一阶段为单轮主跑，无重复观测，不估运行级方差。产出：逐题 C−B 配对表（n=12 留出对，题集随预注册冻结）+ 差值点估计（C独过数−B独过数）。可附 McNemar 精确检验（binomial exact，基于不一致对数）p 值仅作描述性参考——该 p 只刻画跨题抽样变异，不刻画单轮模型随机性；按既有规范（显著性须 n≥30），第一阶段禁止任何统计显著性声明，禁止任何「差=噪声」或「差=信号」归因。原第5项方差判读规则整体移至第二阶段，第一阶段不得引用。

> 数值注记（Qoder 核准；只作裁1支撑，不替代冻结正文）：
> McNemar 精确检验 n=12 配对下，给定不一致总数 d 的最小可达双侧 p = 2×0.5^d：d=3→0.25、d=4→0.125、d=5→0.0625、d=6→0.03125 方达 p<0.05，且需全部同向（b=0 或 c=0）。这是给定 d 下的最小可达 p；单轮设计下该 p 不刻画运行级随机性，不得据此替代裁1正文。

> 裁2：
> 合取信号（第一阶段观察性口径）：① C 独过题数 ≥ B 独过题数（单轮主跑观察性方向，含平局，不构成显著性或信号超噪声结论）；② 至少 1 个经人工审确认的 C 独过真复用案例（外层机读留证：引理溯源 + proof term 提取，禁模型自报）。①②同时满足仅记「合取信号方向性满足（观察性）」，作为何工裁量是否启动第二阶段的输入，信号超噪声的最终确认以第二阶段预注册为准。

> 裁3：
> 失败重跑缓冲 = 0.256M/1.8h（~7–8 会话，token 与时间任一先到即停）。重跑不新批预算；主跑、preflight、探针、重跑及一切辅助调用的 token/时间消耗均计入 2.2M/18h 总上限，任一触顶即停机报批，禁自动续跑。重跑仅限 harness_error/环境故障（以外层机读失败码为准）；模型未做出/UNSOLVED 不是重跑理由；别名漂移与隔离失败按既有条款该题作废，不占缓冲、不得豁免。每次重跑落台账：原会话ID、失败码、新会话ID、消耗。


### 5.4 第二阶段 k=3（本件不授权）

- k=3 整体移至第二阶段；视首轮主跑信号决定是否启动；届时**单独预算、单独预注册或注册修正案**。
- **第二阶段是否启动只能由「何工裁量 + 书面记录」决定，第一阶段观察性结果为输入；本件禁写任何自动触发阈值、自动启动或“达到某阈值即启动”的措辞。**
- 本件不生成 `k3_sample.json`，不分配 k=3 会话，不把 0.256M 余额用于底噪。
- 原“4–6 题分层抽样、36–54 会话”仅作为第二阶段设计输入，不构成本阶段执行授权。

## 6. 预算（方案 B，已拍板）

### 6.1 裁决

```yaml
budget_decision: B
decided_by: 何晓健（何工）
decided_at: 2026-12-03 15:37:20 GMT+8
source: 预算裁决_方案B_20261203.md
change_ledger: CR-20261203-002（sha256 `369b80475198ba3daf885e8d3f8019dbbfd3b58ce0a5972b8ef827529ae264cb`）
budget_option: OPEN-BUDGET-01 = CLOSED（选项 B；仅闭合预算选项，不闭合 Qoder 复核）
scope: 第一阶段单轮主跑；k=3 移至第二阶段
```

### 6.2 预算表（30k/会话硬上限）

| 项 | 会话/次数 | tokens / 墙钟 |
|---|---:|---:|
| 主跑 18 题 × A/B/C | 54 | 1.62M / 13.5h |
| 20% 冗余（§6.2.1 逐项枚举） | — | 0.324M / 2.7h |
| **第一阶段小计** | **54** | **1.944M / 16.2h** |
| 2.2M 硬上限余额（§6.3 重跑缓冲） | ~7–8 | **0.256M / 1.8h** |
| k=3 底噪 | — | **第二阶段，单独预算；本阶段 0** |

#### 6.2.1 0.324M 冗余逐项枚举

| 项 | 次数/会话 | 上限 tokens | 上限时间 |
|---|---:|---:|---:|
| preflight（auth + 模型回显 + usage 形状） | 2 | 0.060M | 15 min |
| kernel 泄漏探针（18 目标） | 18 | 0.180M | 90 min |
| prompt/packet/render dry-run | 3 | 0.030M | 15 min |
| transport/环境重试 | 2 | 0.054M | 42 min |
| **合计** | **25** | **0.324M** | **162 min = 2.7h** |

- 上述每项均计入 2.2M/18h 总上限；任一项超其小计，停机报批。
- **0.324M 不是主跑超支暗池**：主跑每会话仍 30k 硬 cap、主跑合计不得超 1.62M；主跑超 1.62M 立即停机，不得用冗余补主跑。
- 冗余项未用完的额度**不得重分配、不得转主跑、不得转底噪**；只按原项使用，余额留在总上限内不消耗。
- 0.324M 与 §6.3 的 0.256M 重跑缓冲是两笔不同额度，不得混用。

### 6.3 余额处置（失败重跑缓冲，逐字冻结）

> 失败重跑缓冲 = 0.256M/1.8h（~7–8 会话，token 与时间任一先到即停）。重跑不新批预算；主跑、preflight、探针、重跑及一切辅助调用的 token/时间消耗均计入 2.2M/18h 总上限，任一触顶即停机报批，禁自动续跑。重跑仅限 harness_error/环境故障（以外层机读失败码为准）；模型未做出/UNSOLVED 不是重跑理由；别名漂移与隔离失败按既有条款该题作废，不占缓冲、不得豁免。每次重跑落台账：原会话ID、失败码、新会话ID、消耗。

- 0.256M 与 §6.2.1 的 0.324M 是两笔不同额度；不得把 0.324M 未用额度转入重跑缓冲，也不得把 0.256M 用于底噪。
- 重跑必须回填 `run_manifest`：`original_session_id`、`failure_code`、`new_session_id`、`rerun_tokens`、`rerun_seconds`。
- 余额耗尽仍失败：按 §5.2 与预注册排除标准处理，报告实际有效 n；不得静默补跑。
- 上述排除句是本件操作性补充，不在裁3冻结正文内；裁3正文结束于「每次重跑落台账：原会话ID、失败码、新会话ID、消耗。」


### 6.4 硬上限（不变）

```yaml
per_session_cap_tokens: 30000
per_session_wall_seconds: 900
per_session_turns: 20
phase_1_cap_tokens: 2200000
phase_1_cap_hours: 18
stop_rule: projected_usage > cap => stop before next session, report, no auto-resume
provider_switch: forbidden
failure_rule: stop and report
degradation_default: false
```

- 超限即停机报批；禁止自动续跑；禁止自动切换 provider。
- 不把 `total_cost_usd=0` 写成零成本实验。


## 7. 成本独立取数

- 唯一来源：`codebuddy --output-format json` 的 `usage` 与 `result_usage`。
- 逐题原样落盘 `raw/<run_id>.json`；脚本求和；不手填、不模型自报。
- 必须检查：
  - `totalTokens == inputTokens + outputTokens`；
  - `inputTokensDetails[].cached_tokens` 存在；
  - `outputTokensDetails[].reasoning_tokens` 存在；
  - `total_cost_usd` 存在；标 `pricing=subscription_reported`。
- 缺任一项：`COST_UNVERIFIED`；该会话不得计入“成本独立可取数”闭合结论。
- 不把 `total_cost_usd=0` 写成零成本实验。

---

## 8. 六项隔离可执行断言

脚本：`isolation_gate.py`（sha256 `077c1e68c3dd4b81b45cf5e785812a97bfceef2da000930e8776ea8d45b7bb49`）。  
自测：`ISOLATION_GATE_SELFTEST.json`（sha256 `8ba8fc29b6edc51c191533bdb41d91e3242aa5161b0dbe4a613dac0bcb2526dd`），**18 个正负例全过**，`ok=true`。

| # | 断言 | 实现 | 失败动作 |
|---:|---|---|---|
| 1 | 会话存储运行期无新增/删除/修改 | `assert_session_store_unchanged(before, after)`；两个根 `~/.codebuddy/sessions`、`~/.codebuddy/projects` 合并做逐文件 sha 清单 | `ABORT_SESSION_STORE` |
| 2 | 每题全新空 cwd，无 `AGENTS.md` / `CLAUDE.md` / `.git` / `.codebuddy` | `assert_fresh_cwd(cwd)`；目录必须为空 | `ABORT_CWD` |
| 3 | 用户记忆 + skills 冻结不变 | `assert_frozen_unchanged(before, after)`；开跑前清单，每题后复算 | `ABORT_FROZEN_INPUT` |
| 4 | 处理组−对照组差集排除公共路径后 = 声明载荷；同时查删除、共有文件改动、白名单漂移 | `assert_payload_diff(...)`；传入 `control_hashes`/`treatment_hashes`/`baseline_hashes`/`public_invariant`，`require_hashes=True`；`(treatment−control)−public == declared`，`control−treatment−public` 必须为空，共有文件 sha 必须一致，invariant 路径须 baseline/control/treatment 三方一致 | `ABORT_PAYLOAD` |
| 5 | transcript 无跨题字符串 | `assert_no_cross_problem_strings(transcripts, forbidden)`；每题 sentinel 不得出现在他题 | `ABORT_CROSS_TALK` |
| 6 | `--tools` 白名单双臂一致 | `assert_tools_whitelist_equal(control_args, treatment_args)`；排序后精确相等 | `ABORT_TOOLS` |

### 8.1 第 4 条补齐的三类负例（实现在 SELFTEST）

| 新负例 | 覆盖 | 预期 |
|---|---|---|
| `payload_common_changed_negative` | 两组共有普通文件内容改动（路径差集看不见） | `common file content changed` |
| `payload_deleted_negative` | control 有、treatment 无的删除 | `control files deleted from treatment` |
| `payload_public_changed_negative` | 白名单路径中途变化（baseline/control/treatment 三方） | `public invariant drift` |

原 15 用例保留；新增 3 个负例后共 **18** 个用例。

### 8.2 allowlist v3、算法与白名单边界

- 当前引用：`PUBLIC_PATH_ALLOWLIST_20261203.json`（v3，sha256 `5a4112de2b7ba9c63afe62892666c3e8c90b1b03e05db0f29cd3e6bb0b71c80b`）。
- 生成器：`allowlist_hash.py`（sha256 `cceae286f6a74808705f43b56b8e91005c8cc153124b6b5d10b375b3aac4f892`）。
- 复算：`python3 allowlist_hash.py --input PUBLIC_PATH_ALLOWLIST_20261203.json --check` 只校验 `invariant_required=true` 的 5 条，返回 `ok=true`；`--check-all` 会因 logs/local_storage 运行期漂移而失败，这是设计预期，不作为封板门。
- 算法字段已写入 v3 的 `hash_algorithm`：目录递归普通文件，忽略 symlink；按 POSIX 相对路径（UTF-8/Unicode code point）升序；每文件 `H.update(relpath UTF-8)` + `H.update(b'\x00')` + `H.update(sha256(file).digest())`；空目录为 `sha256(b'')`；文件级直接 `sha256(file bytes)`；absent 为 `null`；路径不带 `./` 或 `/`。
- 8 条路径：5 条 `invariant_required=true`（codebuddy skills、settings、workbuddy skills、workbuddy memory、auth），2 条 `invariant_required=false`（codebuddy logs、local_storage，运行期 CLI 会写），1 条 absent（用户级 personal memory，`sha256=null`，不伪造）。
- 第 4 条：8 条全部作为公共路径从差集中排除；`invariant_required=true` 的 5 条另做 baseline/control/treatment 三方一致断言；logs/local_storage 只排除、不做“全程不变”断言（否则运行期必写会误报）。这是对 Qoder “白名单路径全程不变”的必要边界，提请 Qoder 明确认可。
- v1/v2 保留：`PUBLIC_PATH_ALLOWLIST_20261203_v1.json`（sha `f46115ea…`）、`..._v2.json`（sha `8413fc5c…`）；v3 不覆盖历史。


### 8.3 排除治理（Qoder 第3项①②③，逐字落地）

> ① 排除名单以当前 3 条冻结、随 prereg 落盘并记哈希，跑批后不得追加，变更走 CR + 复审（`payload_public_changed_negative` 已覆盖中途改白名单，认可）；
> ② 排除项逐题记录前后哈希作为运行期痕迹留证；
> ③ 门禁判定只允许引用 `--check`（invariant 模式）——须在同一次行级指认中确认无任何门禁/阈值代码引用 `--check-all` 的 ok:false 作判据。

- 冻结清单：`EXCLUSION_MANIFEST_20261203.json`，sha256 `aac43b2c538ec31b3b432961953a42d17e193167a96a3629eb265361dcaef168`；3 条为：
  1. `~/.codebuddy/local_storage`
  2. `~/.codebuddy/logs`
  3. `~/.workbuddy/user-d617c12a-50e5-464d-9245-b5cd8a515be4-personal/memory`
- 这 3 条在 allowlist v3 中均为 `invariant_required=false`；v3 sha256 `5a4112de2b7ba9c63afe62892666c3e8c90b1b03e05db0f29cd3e6bb0b71c80b`。跑批开始后不得追加任何排除项；变更只能走 `CR + Qoder 复审`，并重新冻结本清单与 allowlist。
- ② 逐题痕迹：每个 `(problem, arm, session)` 对上述 3 条各记录 `before_sha256`、`after_sha256`、`changed`、`recorded_at`，落 `raw/exclusion_trace/<run_id>.json`，并把该文件 sha 回填 `run_manifest.rows[].exclusion_trace_sha256`。缺记录即 `EXCLUSION_TRACE_MISSING`，不得用“运行期必写”豁免。
- ③ 行级指认：见 `V05_BRANCH_A_ATTESTATION_20261203.md`（sha256 `493c8f253cc0e2ea1d149ede4edb4b2a39fd83399f064611f19dc06ab351ed90`）；结论为 **BRANCH_A**，且全仓无门禁/阈值代码引用 `--check-all` 的 `ok:false`。门禁只允许引用 `--check`（invariant 模式）。

### 8.4 M3 逐文件清单登记（RUN_AUTHORIZED=true 前置，非封板前置）

- **M3 登记：** 清单由同一 `allowlist_hash.py` 产出（同源，不得另行手写），落盘后回灌 sha；本清单不阻断 `SEALED`，但阻断 `RUN_AUTHORIZED=true`。
- 生成命令：`python3 allowlist_hash.py --input PUBLIC_PATH_ALLOWLIST_20261203.json --file-manifest-out PUBLIC_PATH_FILE_MANIFEST_M3.json`。
- 覆盖范围：仅 `invariant_required=true` 的 5 条；每条含 `source_allowlist_sha256` 与 `generator_sha256`，均为脚本实算；mutable 的 3 条排除项走 §8.3 的逐题前后哈希，不进入该基线。
- 落盘后回灌：`run_manifest.m3_file_manifest_sha256` 由脚本写入；运行期 `--check` 报 mismatch 时，只能用该逐文件基线归因漂移文件，禁止手工补列或反向重建。
- 本件不预生成该清单（`run_authorized=false`）；M3 登记阶段由同一生成器产出，生成器 sha 见 §10。


## 9. `run_manifest` schema

```json
{
  "schema": "math_exp.prereg.run_manifest/1",
  "prereg_sha256": "<封板后由脚本填入>",
  "m3_file_manifest_sha256": "<M3 生成后回灌>",
  "batch_id": "<batch>",
  "rows": [
    {
      "run_id": "<problem>-<arm>-r<repeat>",
      "problem_id": "P09",
      "group": "holdout",
      "arm": "A|B|C",
      "repeat": 1,
      "session_id": "<fresh>",
      "model_id": "space-bunny",
      "request_model_id": "space-bunny",
      "provider": "workbuddy",
      "channel_version": "2.188.1",
      "phase": 1,
      "problem_sha256": "<script>",
      "prompt_sha256": "<script>",
      "started_at": "<ISO8601>",
      "ended_at": "<ISO8601>",
      "solve_elapsed_s": 0.0,
      "usage": {
        "requests": 1,
        "inputTokens": 0,
        "outputTokens": 0,
        "totalTokens": 0,
        "cached_tokens": 0,
        "reasoning_tokens": 0,
        "total_cost_usd": 0,
        "pricing": "subscription_reported"
      },
      "raw_json_path": "raw/<run_id>.json",
      "raw_json_sha256": "<script>",
      "exclusion_trace_sha256": "<script; raw/exclusion_trace/<run_id>.json>",
      "lean_rc": 0,
      "verify_rc": 0,
      "status": "proved|failed|timeout|refused|disproved_verified|false_proved|unsound|harness_error",
      "rerun_reason": "none|harness_error|environment_failure|transport_failure",
      "cumulative_tokens": 0,
      "evidence_sha256": "<script>"
    }
  ]
}
```

- 开跑前只生成空模板；逐题追加；禁止手填任何 sha/usage。
- 每行必须能回指 `raw/<run_id>.json`；缺 `usage` 即 `COST_UNVERIFIED`。
- `status` 由评测器写；人工不得改。

---

## 10. 证据清单（脚本可复核）

| 证据 | SHA-256 |
|---|---|
| `AUTH_GATE_PROBE_20261203_v2.json` | `3264a951c6effd2c400a718429afd2758e6f2d6bfed5e3cade25568fd7eb9e9d` |
| `AUTH_GATE_PROBE_20261203.json`（首版，保留不改） | `6e0acccc32856d851326d4553cb5fcc306bddcfb4f6986197378949c51a3e181` |
| `PUBLIC_PATH_ALLOWLIST_20261203.json`（v3） | `5a4112de2b7ba9c63afe62892666c3e8c90b1b03e05db0f29cd3e6bb0b71c80b` |
| `PUBLIC_PATH_ALLOWLIST_20261203_v2.json`（保留） | `8413fc5c94b625c882b2e11adc63fa3b99143320106a032ca44d6e2238342a66` |
| `PUBLIC_PATH_ALLOWLIST_20261203_v1.json`（原稿） | `f46115ea795c14cab820507cf7cf8d1752d48bb5265072c207e91049100543b3` |
| `allowlist_hash.py` | `cceae286f6a74808705f43b56b8e91005c8cc153124b6b5d10b375b3aac4f892` |
| `EXCLUSION_MANIFEST_20261203.json` | `aac43b2c538ec31b3b432961953a42d17e193167a96a3629eb265361dcaef168` |
| `V05_BRANCH_A_ATTESTATION_20261203.md` | `493c8f253cc0e2ea1d149ede4edb4b2a39fd83399f064611f19dc06ab351ed90` |
| `isolation_gate.py` | `077c1e68c3dd4b81b45cf5e785812a97bfceef2da000930e8776ea8d45b7bb49` |
| `ISOLATION_GATE_SELFTEST.json` | `8ba8fc29b6edc51c191533bdb41d91e3242aa5161b0dbe4a613dac0bcb2526dd` |
| `预算裁决_方案B_20261203.md` | `71492c36bc547b94f94058b234daeda4daf94d1f6391a44e430c62c150bb5b54` |
| `changelog/CHANGELOG.md`（CR-20261203-002） | `369b80475198ba3daf885e8d3f8019dbbfd3b58ce0a5972b8ef827529ae264cb` |
| `~/.local/bin/codebuddy-tui` | `1656a7d604c645d3ab4bf72f85edb391be6d8ee27aa3115179438ab73337671a` |

**命名空间处置：** 首版 probe 的 `epg.prereg.*` 前缀已由 `AUTH_GATE_PROBE_20261203_v2.json`（`math_exp.prereg.auth_gate.probe/1`）取代；首版保留不改，作为命名空间瑕疵留证。

**allowlist 算法：** 见 §8.2；v3 的 `hash_algorithm` 字段与生成器 `allowlist_hash.py` 同时交付，Qoder 可独立复算；`--check` 只校验 5 条 invariant，`--check-all` 的 mutable 漂移为预期；文件级条目可直接 `shasum -a 256`。

**复审包：** v0.5 正文、V05 行级指认、排除清单、本清单、裁决 md、probe v2、allowlist v3/v2/v1、isolation_gate 实物、allowlist_hash 生成器、全部 sha 均在 bundle 内。


## 11. 封板清单

- [x] 何工书面选定 **方案 B**（2026-12-03 15:37:20，`预算裁决_方案B_20261203.md`）；
- [x] 变更台账 `CR-20261203-002` 记录 `OPEN-BUDGET-01 = CLOSED（选项 B）`；
- [x] auth_gate v2 证据（sha `3264a951…`）与首版留证；
- [x] 六项隔离断言可执行化；18 个正负例全过（含三类新负例）；
- [x] allowlist v3 含算法字段与生成器；
- [x] Qoder v0.4 **CONDITIONAL_PASS** 两项收尾已补：分支 A 行级指认、排除治理条款；
- [x] 排除清单 `EXCLUSION_MANIFEST_20261203.json` 冻结并记 sha；
- [ ] Qoder v0.5 核 sha（由 Qoder 转档；SCNet 不自行转 SEALED）；
- [ ] M3 逐文件清单生成并回灌 sha（`RUN_AUTHORIZED=true` 前置，非封板前置）；
- [ ] P1 第 3 步引理提取 + kernel 泄漏探针完成并留证；
- [ ] P1 第 4 步 prompts/packet/verify 改造完成，B/C 字节 diff 仅 `{{LEMMAS}}`；
- [ ] FREEZE 重冻结完成，旧 FREEZE 归档，new sha 补写；
- [ ] 每批次 `codebuddy` preflight 留证；
- [ ] `run_manifest` 空模板生成（54 行，不含 k=3）；
- [ ] 本文件转 `SEALED`，单文件 SHA 由脚本实算并登记；
- [ ] 何工书面批准“可开跑”。

**未完成任一项：`run_authorized=false`，一题不得跑。**
**注意：k=3 不在本清单；第二阶段另行预注册。**
**有效留出对 <10：第一阶段不出方向性结论，仅出数据报告并停机报批。**

## 12. 当前结论

```text
PREREG_STATUS      = SEAL_CANDIDATE v0.5
BUDGET_DECISION    = B (2026-12-03 15:37:20)
OPEN_BUDGET_01     = CLOSED (option B; budget only)
AUTH_GATE          = PASS (v2; batch preflight required)
ISOLATION_ASSERTIONS = PASS (18/18 selftest cases)
QODER_V0_3         = NOT_SEALED_HOLD
QODER_V0_4         = CONDITIONAL_PASS
QODER_V0_5         = PENDING_SHA_REVIEW
BRANCH_ATTESTATION = BRANCH_A (V05_BRANCH_A_ATTESTATION_20261203.md)
SEAL_STATUS        = PENDING_QODER
RUN_AUTHORIZED     = false
```

**下一步：Qoder 核 v0.5 的 sha 后转档；SCNet 不自行转 `SEALED`、不置 `run_authorized=true`。**
