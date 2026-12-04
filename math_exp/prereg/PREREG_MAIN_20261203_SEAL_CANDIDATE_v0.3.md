# math_exp 主试验预注册 · 封板候选 v0.3（方案 B）

> 文件状态：**SEAL_CANDIDATE v0.3 · 待 Qoder 复核 · 未封板 · 不得开跑**
> 起草：SCNet ｜ 日期：2026-12-03 ｜ 依据：何工 2026-12-03 五条批复、14:05 Space-Bunny 裁决、15:21 auth_gate 闭合、15:37:20 方案 B 预算裁决
> 本文件只用于 Qoder 复核；**不是执行授权**。
> `budget_decision = B`；`seal_status = PENDING_QODER`；`run_authorized = false`。Qoder 无异议并由何工核转正式封板前，不跑一题。

---

## 0. 封板状态

```yaml
prereg_version: v0.3
status: SEAL_CANDIDATE
budget_decision: B
budget_decision_source: 何工 2026-12-03 15:37:20
seal_status: PENDING_QODER
run_authorized: false
last_updated: 2026-12-03
```

方案 B 已关闭预算选项；本件仍不是封板件。Qoder 需先复核本件及三项 `QODER-PENDING-01/02/03` 口径（§5.3），无异议后由何工核转 `SEALED`；`run_authorized` 保持 false。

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
| 12 | `isolation_evidence` | `isolation_gate.py`（sha256 `38e90e3c4cc7f6d356ed5dd58f69ac7c604d46fd34137f0f07c08a5523aa3a81`）+ `ISOLATION_GATE_SELFTEST.json`（sha256 `157edc75cc79ab7c3bd3a7e8d3f0e9a4e9cc27bbd32f15220983f0cf6273c749`）；15 个正负例全过，第 4 条已含公共路径排除 |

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
3. 三臂顺序按 `sha256("PREREG_MAIN_V0.2|" + problem_id + "|" + repeat)` 排序，排序结果开跑前落盘。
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

- `b = C 成功且 B 失败`；`c = C 失败且 B 成功`；`delta = b - c`；
- 单侧精确 McNemar 作为描述性检验；**`alpha` 与“显著/不显著”声明待 `QODER-PENDING-01` 裁定**，本件不预设 0.05 结论；
- 报告 `delta` 的 95% CI、逐题原始回执、`C_only`/`B_only` 题号；
- 不做事后改端点、按题挑结果、把 `refused` 计为正确。

---

## 5. 第一阶段分析计划（单轮主跑，**不含 k=3**）

### 5.1 假设与检验力

- `H1`：在 18 题配对成功口径上，C 的方向优于 B；`H0`：C 不优于 B。
- 第一阶段只有 **单轮主跑 54 会话**（18 题 × A/B/C），**不做 k=3、不做重复底噪、不做局部补跑**。
- 18 个配对、每臂 18 次观测，检验力有限；不得把“未达显著”写成“无差异”，也不得把“点估计为正”写成“显著优于”。
- Qoder 未裁前，主分析只出：逐题配对表、`b/c/delta`、McNemar 精确检验结果、95% CI；**不声明统计显著性**，不设“显著/不显著”二元结论。

### 5.2 分析集

- 主分析集 = 18 题 × A/B/C 的 54 个计划会话；按 ITT 口径报告全部结果。
- 不因模型没做出来而剔除；`harness_error`/环境故障按 §6.3 的余额规则处理，并在报告中单列。
- 不做事后按题挑选、不按结果改端点、不把 `refused` 计为正确。
- A 为基线参照；主比较仍为 C vs B。

### 5.3 Qoder 待裁口径（`QODER-PENDING-01/02/03`，不得默认闭合）

| 编号 | 缺口 | 本件占位 | 待 Qoder 明确 |
|---|---|---|---|
| `QODER-PENDING-01` | k=3 移走后第一阶段噪声判读依据 | 暂按“McNemar 精确检验 + 只出点估计/CI，不作统计显著性声明”占位 | 是否接受该口径；若不接受，给出唯一替代 |
| `QODER-PENDING-02` | 「C≥B」合取信号在无底噪下如何表述 | 暂降为“观察性方向”，不写“显著” | 是否必须统一为“观察性方向”，以及是否允许“C≥B”字样 |
| `QODER-PENDING-03` | 0.256M 余额作重跑缓冲与硬上限是否自洽 | 暂写“重跑不新批预算，但计入 2.2M 总上限；仅 harness_error/环境故障” | 是否接受；是否要求把“重跑不计入新预算但计入总上限”写死 |

**这三条未裁定前，本件不得转 SEALED。**

### 5.4 第二阶段 k=3（本件不授权）

- k=3 整体移至第二阶段；视首轮主跑信号决定是否启动；届时**单独预算、单独预注册或注册修正案**。
- 本件不生成 `k3_sample.json`，不分配 k=3 会话，不把 0.256M 余额用于底噪。
- 原“4–6 题分层抽样、36–54 会话”仅作为第二阶段设计输入，不构成本阶段执行授权。


## 6. 预算（方案 B，已拍板）

### 6.1 裁决

```yaml
budget_decision: B
decided_by: 何晓健（何工）
decided_at: 2026-12-03 15:37:20 GMT+8
source: 预算裁决_方案B_20261203.md
scope: 第一阶段单轮主跑；k=3 移至第二阶段
```

### 6.2 预算表（30k/会话硬上限）

| 项 | 会话数 | tokens / 墙钟 |
|---|---:|---:|
| 主跑 18 题 × A/B/C | 54 | 1.62M / 13.5h |
| 20% 冗余 | — | 0.324M / 2.7h |
| **第一阶段小计** | **54** | **1.944M / 16.2h** |
| 2.2M 硬上限余额 | ≈8 会话 | **0.256M / 1.8h** |
| k=3 底噪 | — | **第二阶段，单独预算；本阶段 0** |

### 6.3 余额处置（重跑缓冲）

- 0.256M / 1.8h 仅作**失败重跑缓冲**：`harness_error`、环境故障、通道瞬时故障。
- **模型没做出来不是重跑理由**；不得用余额补做 k=3、底噪或“再试几次”。
- 30k/会话下余额仅容约 8 会话，低于原批复③的 4 题×3 臂×k=3=36 会话下限；**跑出来的不是合规底噪**。
- 重跑不新批预算，但**计入 2.2M / 18h 总上限**；每次重跑须在 `run_manifest` 记 `rerun_reason` 与累计用量。
- 本条与 `QODER-PENDING-03` 绑定；Qoder 未确认前，重跑缓冲只作占位，不先行使用。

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

脚本：`isolation_gate.py`（sha256 `38e90e3c4cc7f6d356ed5dd58f69ac7c604d46fd34137f0f07c08a5523aa3a81`）。  
自测：`ISOLATION_GATE_SELFTEST.json`（sha256 `157edc75cc79ab7c3bd3a7e8d3f0e9a4e9cc27bbd32f15220983f0cf6273c749`），15 个正负例全过，`ok=true`。

| # | 断言 | 实现 | 失败动作 |
|---:|---|---|---|
| 1 | 会话存储运行期无新增/删除/修改 | `assert_session_store_unchanged(before, after)`；两个根 `~/.codebuddy/sessions`、`~/.codebuddy/projects` 合并做逐文件 sha 清单 | `ABORT_SESSION_STORE` |
| 2 | 每题全新空 cwd，无 `AGENTS.md` / `CLAUDE.md` / `.git` / `.codebuddy` | `assert_fresh_cwd(cwd)`；目录必须为空 | `ABORT_CWD` |
| 3 | 用户记忆 + skills 冻结不变 | `assert_frozen_unchanged(before, after)`；开跑前清单，每题后复算 | `ABORT_FROZEN_INPUT` |
| 4 | 处理组−对照组文件差集，排除公共路径后 = 声明的经验载荷 | `assert_payload_diff(control, treatment, declared, public_paths)`；`(treatment − control) − public_paths == declared`，且载荷不得出现在对照组 | `ABORT_PAYLOAD` |
| 5 | transcript 无跨题字符串 | `assert_no_cross_problem_strings(transcripts, forbidden)`；每题 sentinel 不得出现在他题 | `ABORT_CROSS_TALK` |
| 6 | `--tools` 白名单双臂一致 | `assert_tools_whitelist_equal(control_args, treatment_args)`；排序后精确相等 | `ABORT_TOOLS` |

**执行口径：** 每批次开跑前跑 `isolation_gate.py check`；任一条失败即停机，不自动重试、不换臂重跑。  
**公共路径：** 第 4 条使用 `PUBLIC_PATH_ALLOWLIST_20261203.json`（v2，sha256 `8413fc5c94b625c882b2e11adc63fa3b99143320106a032ca44d6e2238342a66`）；8 条路径中 7 条有脚本重算的 `dir_sha256`/文件 sha，`~/.workbuddy/user-d617c12a-…-personal/memory` 当前 `kind=absent`、`sha256=null`（不得伪造哈希）。`PUBLIC_PATH_ALLOWLIST_20261203_v1.json`（sha `f46115ea…`）保留为原稿，因 v1 的目录哈希为 null 且 entries 与实况不符。白名单跑批后不得追加或替换。

---

## 9. `run_manifest` schema

```json
{
  "schema": "math_exp.prereg.run_manifest/1",
  "prereg_sha256": "<封板后由脚本填入>",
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
| `PUBLIC_PATH_ALLOWLIST_20261203.json`（v2） | `8413fc5c94b625c882b2e11adc63fa3b99143320106a032ca44d6e2238342a66` |
| `PUBLIC_PATH_ALLOWLIST_20261203_v1.json`（原稿） | `f46115ea795c14cab820507cf7cf8d1752d48bb5265072c207e91049100543b3` |
| `isolation_gate.py` | `38e90e3c4cc7f6d356ed5dd58f69ac7c604d46fd34137f0f07c08a5523aa3a81` |
| `ISOLATION_GATE_SELFTEST.json` | `157edc75cc79ab7c3bd3a7e8d3f0e9a4e9cc27bbd32f15220983f0cf6273c749` |
| `预算裁决_方案B_20261203.md` | `71492c36bc547b94f94058b234daeda4daf94d1f6391a44e430c62c150bb5b54` |
| `~/.local/bin/codebuddy-tui` | `1656a7d604c645d3ab4bf72f85edb391be6d8ee27aa3115179438ab73337671a` |

**命名空间处置：** 首版 probe 的 `epg.prereg.*` 前缀已由 `AUTH_GATE_PROBE_20261203_v2.json`（`math_exp.prereg.auth_gate.probe/1`）取代；首版保留不改，作为命名空间瑕疵留证。

---

## 11. 封板清单

- [x] 何工书面选定 **方案 B**（2026-12-03 15:37:20，`预算裁决_方案B_20261203.md`）；
- [x] auth_gate v2 证据（sha `3264a951…`）与首版留证；
- [x] 六项隔离断言可执行化（15 个正负例全过）；
- [ ] Qoder 十二字段、六项隔离断言与 `QODER-PENDING-01/02/03` 复核通过；
- [ ] P1 第 3 步引理提取 + kernel 泄漏探针完成并留证；
- [ ] P1 第 4 步 prompts/packet/verify 改造完成，B/C 字节 diff 仅 `{{LEMMAS}}`；
- [ ] FREEZE 重冻结完成，旧 FREEZE 归档，new sha 补写；
- [ ] 每批次 `codebuddy` preflight 留证；
- [ ] `run_manifest` 空模板生成（54 行，不含 k=3）；
- [ ] 本文件转 `SEALED`，单文件 SHA 由脚本实算并登记；
- [ ] 何工书面批准“可开跑”。

**未完成任一项：`run_authorized=false`，一题不得跑。**
**注意：k=3 不在本清单；第二阶段另行预注册。**

---

## 12. 当前结论

```text
PREREG_STATUS        = SEAL_CANDIDATE v0.3
BUDGET_DECISION      = B (2026-12-03 15:37:20)
AUTH_GATE            = PASS (v2, batch preflight required)
ISOLATION_ASSERTIONS = PASS (15/15 selftest cases)
QODER_PENDING        = 01, 02, 03 (noise reading / C>=B wording / rerun buffer)
SEAL_STATUS          = PENDING_QODER
RUN_AUTHORIZED       = false
```

**下一步：Qoder 复核本件与三项 `QODER-PENDING`；无异议后由何工核转正式封板。封板前 `run_authorized` 保持 false，一题不得跑。**
