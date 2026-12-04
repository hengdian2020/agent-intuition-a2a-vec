# math_exp 主试验预注册 · 封板候选 v0.2

> 文件状态：**SEAL_CANDIDATE · 未封板 · 不得开跑**
> 起草：SCNet ｜ 日期：2026-12-03 ｜ 依据：何工 2026-12-03 五条批复、14:05 Space-Bunny 裁决、15:21 auth_gate 闭合
> 本文件只用于 Qoder 复核与何工预算拍板；**不是执行授权**。
> `SEAL_BLOCKER = OPEN-BUDGET-01`；在何工书面选定预算方案前，不生成最终封板 SHA，不跑一题。

---

## 0. 封板状态

```yaml
prereg_version: v0.2
status: SEAL_CANDIDATE
seal_status: BLOCKED
seal_blocker: OPEN-BUDGET-01
run_authorized: false
last_updated: 2026-12-03
```

本候选件已完成 Qoder 十二字段、auth_gate 证据引用、六项隔离可执行断言；唯一未决项是预算算术冲突（§6）。预算拍板后，只改 `budget_decision` 与 `seal_status` 两处，再由脚本实算单文件 SHA，转为 `SEALED`。

---

## 1. Qoder 十二字段（逐项写死）

| # | 字段 | 写死值 |
|---:|---|---|
| 1 | `solver_model_id` | `space-bunny`（CLI 回显 `requestModelId=space-bunny`，精确相等；别名漂移条款适用） |
| 2 | `solver_channel` | `codebuddy` CLI **2.188.1**；实际二进制 `/Users/apple/.workbuddy/binaries/node/workspace/bin/codebuddy`；固定启动器 `~/.local/bin/codebuddy-tui`（sha256 `1656a7d604c645d3ab4bf72f85edb391be6d8ee27aa3115179438ab73337671a`） |
| 3 | `model_display_name` | `Space-Bunny`（仅展示名；机器判定一律用 `requestModelId`） |
| 4 | `prover_model` / `prover_provider` | `deepseek/deepseek-v4-flash` / `deepseek`（SCNet 侧；8/8 dev proofs 已 `proved`，冻结于 `math_exp/dev_proofs/`） |
| 5 | `session_isolation` | 每题全新空 cwd；全新 `--session-id`；`--no-session-persistence`；不 resume、不共享上下文；不读其他臂输出；`session_store_roots=[~/.codebuddy/sessions, ~/.codebuddy/projects]` 运行期零新增；六项断言见 §8 |
| 6 | `usage_source` | 仅 `codebuddy --output-format json` 的 `usage` 与 `result_usage`；逐题原样落盘；**不采用模型自报** |
| 7 | `cost_criterion` | `totalTokens == inputTokens + outputTokens`；`inputTokensDetails.cached_tokens` 与 `outputTokensDetails.reasoning_tokens` 必须存在；`total_cost_usd` 记 reported，标 `pricing=subscription_reported`；缺 usage → `COST_UNVERIFIED`，不得计入成本结论 |
| 8 | `auth_gate` | **PASS**（2026-12-03 15:24:10）；六项断言全 true；证据 `AUTH_GATE_PROBE_20261203.json`（sha256 `6e0acccc32856d851326d4553cb5fcc306bddcfb4f6986197378949c51a3e181`）；每批次跑批前重跑 preflight，不得复用本日结论 |
| 9 | `degradation_policy` | **禁止降级、禁止切换 provider、禁止改用 SCNet/DeepSeek 代跑**；通道失败即停机报批；结论只允许“跨模型经验复用” |
| 10 | `conclusion_ceiling` | `cross_model_experience_reuse`；不外推到 WorkBuddy 应用会话、其他 CLI 版本或未测模型 |
| 11 | `run_manifest` | schema `math_exp.prereg.run_manifest/1`；每会话一行；字段见 §9；开跑前生成空模板，逐题追加，禁止手填 |
| 12 | `isolation_evidence` | `isolation_gate.py`（sha256 `fa0c47b3f4d9777fdbfda2c4c2a89118c41022b304e8ced692dc588e33592222`）+ `ISOLATION_GATE_SELFTEST.json`（sha256 `6ad316eb2d70280fc0782eec6de57d5c50d98bbedaa6c129963e107424973625`）；13 个正负例全过 |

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
| CLI 版本 | `2.188.1` |
| 登录身份 | `auth_success=mercyhe`、`userId=d617c12a-50e5-464d-9245-b5cd8a515be4`（来源：CLI 登录日志；probe JSON 未内嵌此两字段，待 WorkBuddy 补字段或 Qoder 接受外引） |
| 模型回显 | `providerData.model=space-bunny`、`requestModelId=space-bunny`、`requestModelName=space-bunny` |
| 结果 | `subtype=success`、`is_error=false`、`num_turns=2`、`duration_ms=2963`、`total_cost_usd=0` |
| usage | `requests=1`、`input=23104`、`output=5`、`total=23109`、`cached_tokens=23040`、`reasoning_tokens=0` |
| 恒等式 | `23109 = 23104 + 5` 成立 |
| 六断言 | `model_id_matches`、`usage_nonempty`、`usage_identity`、`has_cached_tokens`、`has_reasoning_tokens`、`exit_success` 全 true |

**注意：** `total_cost_usd=0` 是订阅通道报价，不得写成“零成本实验”；成本判据以 usage 恒等式为主。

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

### 4.3 主分析

- `b = C 成功且 B 失败`；`c = C 失败且 B 成功`；`delta = b - c`；
- 单侧精确 McNemar，`H1: C 优于 B`，`alpha = 0.05`；
- 报告 `delta` 的 95% CI、逐题原始回执、`C_only`/`B_only` 题号；
- 不做跑后改端点、按题挑结果、把 `refused` 计为正确。

---

## 5. k=3 分层与 C−B 临界补跑

### 5.1 分层框（开跑前固定）

| 层 | 题号 | 性质 |
|---|---|---|
| S1 数论/整除 | P09, P11, P16, P17 | 真 |
| S2 和/幂/序 | P10, P13, P18, P20 | 真 |
| S3 代数/根 | P12 | 真 |
| S4 集合/函数 | P14, P15, P19 | 真 |
| S5 边界假命题 | P21–P26 | 假 |

### 5.2 抽样

- 目标 `n=6`；预算不足最低 `n=4`；低于 4 不做 k=3。
- `n=4`：S1、S2、S4 各 1 + S5 1；
- `n=5`：S1、S2、S3、S4 各 1 + S5 1；
- `n=6`：S1、S2、S3、S4 各 1 + S5 2。
- 层内按 `sha256("PREREG_MAIN_V0.2|" + problem_id)` 升序取第 1 个；不使用模型输出、不人工挑题。
- 抽样脚本输出 `k3_sample.json`（题号、层、sha 排序、n、seed），开跑前封板。

`n` 题 × 3 臂 × 3 次 = `9n` 会话：n=4→36，n=5→45，n=6→54。

### 5.3 局部补跑触发（全部满足）

```text
b = C_only, c = B_only, n_disc = b + c
1) delta = b - c ∈ {1, 2}
2) n_disc >= 4
3) 0.05 <= p_one_sided <= 0.20
4) 95% CI 包含 0，且点估计 delta > 0
```

- `p < 0.05`：已有信号，不补跑；
- `p > 0.20` 或 `n_disc < 4`：信息不足，不补跑，报告 `underpowered`；
- `delta <= 0`：C 不优于 B，不补跑。
- 补跑只针对 `C_only ∪ B_only`，最多 6 题；按 `sha256("LOCAL_K3|" + problem_id)` 取 6；每题 3 臂 × 3 次；最多 54 会话。
- 补跑是方差定位，不是第二次主检验；不得据此新增“显著”结论；预算不足即停机报批。

---

## 6. 预算（`OPEN-BUDGET-01`，未拍板）

### 6.1 硬上限

```yaml
phase_1_hard_cap_tokens: 2200000
phase_1_hard_cap_hours: 18
per_session_cap_tokens: 30000
per_session_wall_seconds: 900
per_session_turns: 20
stop_rule: projected_usage > cap => stop before next session, report, no auto-resume
provider_switch: forbidden
```

### 6.2 算术冲突（不得自行选择）

| 项 | 会话 | 30k 口径 |
|---|---:|---:|
| 主跑 18×3 | 54 | 1.62M / 13.5h |
| 20% 冗余 | — | 0.324M / 2.7h |
| 小计 | 54 | **1.944M / 16.2h** |
| 2.2M 剩余 | — | **0.256M / 1.8h** |
| k=3 n=4 | 36 | 1.08M / 9h |
| k=3 n=6 | 54 | 1.62M / 13.5h |
| 局部补跑上限 | 54 | 1.62M / 13.5h |

**按 30k 硬上限：主跑 + k=3 n=4 = 3.024M；n=6 = 3.564M；加局部补跑最高 4.644M。2.2M 与 k=3 要求不能同时成立。**

### 6.3 待何工书面选择

| 选项 | 内容 | 影响 |
|---|---|---|
| A | 第一阶段约 **3.6M / 30h**（主跑 + 20% + k=3 n=6；局部补跑另批） | 保住 k=3 底噪；需改批复上限 |
| B | 维持 **2.2M / 18h**，第一阶段只跑主跑 + 20%；k=3 移第二阶段 | 符合现批复；第一阶段无基线方差 |
| C | 维持 2.2M，按实测均值重算并压缩 k=3 | 需先有小样本实测；不建议 |

**本候选件不选 A/B/C；未选定前 `seal_status=BLOCKED`。**

---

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

脚本：`isolation_gate.py`（sha256 `fa0c47b3f4d9777fdbfda2c4c2a89118c41022b304e8ced692dc588e33592222`）。  
自测：`ISOLATION_GATE_SELFTEST.json`（sha256 `6ad316eb2d70280fc0782eec6de57d5c50d98bbedaa6c129963e107424973625`），13 个正负例全过，`ok=true`。

| # | 断言 | 实现 | 失败动作 |
|---:|---|---|---|
| 1 | 会话存储运行期无新增/删除/修改 | `assert_session_store_unchanged(before, after)`；两个根 `~/.codebuddy/sessions`、`~/.codebuddy/projects` 合并做逐文件 sha 清单 | `ABORT_SESSION_STORE` |
| 2 | 每题全新空 cwd，无 `AGENTS.md` / `CLAUDE.md` / `.git` / `.codebuddy` | `assert_fresh_cwd(cwd)`；目录必须为空 | `ABORT_CWD` |
| 3 | 用户记忆 + skills 冻结不变 | `assert_frozen_unchanged(before, after)`；开跑前清单，每题后复算 | `ABORT_FROZEN_INPUT` |
| 4 | 处理组−对照组文件差集 = 声明的经验载荷 | `assert_payload_diff(control, treatment, declared)`；精确集合相等，且载荷不得出现在对照组 | `ABORT_PAYLOAD` |
| 5 | transcript 无跨题字符串 | `assert_no_cross_problem_strings(transcripts, forbidden)`；每题 sentinel 不得出现在他题 | `ABORT_CROSS_TALK` |
| 6 | `--tools` 白名单双臂一致 | `assert_tools_whitelist_equal(control_args, treatment_args)`；排序后精确相等 | `ABORT_TOOLS` |

**执行口径：** 每批次开跑前跑 `isolation_gate.py check`；任一条失败即停机，不自动重试、不换臂重跑。  
**公共路径：** 第 1/3/4 条使用 `PUBLIC_PATH_ALLOWLIST_20261203.json`（sha256 `f46115ea795c14cab820507cf7cf8d1752d48bb5265072c207e91049100543b3`）；白名单跑批后不得追加。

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
| `AUTH_GATE_PROBE_20261203.json` | `6e0acccc32856d851326d4553cb5fcc306bddcfb4f6986197378949c51a3e181` |
| `PUBLIC_PATH_ALLOWLIST_20261203.json` | `f46115ea795c14cab820507cf7cf8d1752d48bb5265072c207e91049100543b3` |
| `isolation_gate.py` | `fa0c47b3f4d9777fdbfda2c4c2a89118c41022b304e8ced692dc588e33592222` |
| `ISOLATION_GATE_SELFTEST.json` | `6ad316eb2d70280fc0782eec6de57d5c50d98bbedaa6c129963e107424973625` |
| `~/.local/bin/codebuddy-tui` | `1656a7d604c645d3ab4bf72f85edb391be6d8ee27aa3115179438ab73337671a` |

**待 Qoder 复核的形式瑕疵：** `AUTH_GATE_PROBE_20261203.json` 的 `schema` 前缀是 `epg.prereg...`，不是 `math_exp.prereg...`；内容与六断言有效。若 Qoder 要求命名空间精确，需由 WorkBuddy 侧重出 probe，不能手改现有证据。

---

## 11. 封板清单

- [ ] 何工书面选定 `OPEN-BUDGET-01` A/B/C；
- [ ] Qoder 十二字段与六项隔离断言复核通过；
- [ ] P1 第 3 步引理提取 + kernel 泄漏探针完成并留证；
- [ ] P1 第 4 步 prompts/packet/verify 改造完成，B/C 字节 diff 仅 `{{LEMMAS}}`；
- [ ] FREEZE 重冻结完成，旧 FREEZE 归档，new sha 补写；
- [ ] `codebuddy /login` 状态与每批次 preflight 留证；
- [ ] `k3_sample.json` 生成并封板；
- [ ] `run_manifest` 空模板生成；
- [ ] 本文件转 `SEALED`，单文件 SHA 由脚本实算并登记；
- [ ] 何工书面批准“可开跑”。

**未完成任一项：`run_authorized=false`，一题不得跑。**

---

## 12. 当前结论

```text
PREREG_STATUS      = SEAL_CANDIDATE
AUTH_GATE          = PASS (2026-12-03 15:24:10, batch preflight required)
ISOLATION_ASSERTIONS = PASS (13/13 selftest cases)
BUDGET             = OPEN-BUDGET-01
M4_SNAPSHOT        = DELIVERED, NOT_PASS (C2/C3/C4 + solve_elapsed gap)
RUN_AUTHORIZED     = false
```

**下一步只需何工对 `OPEN-BUDGET-01` 作书面选择；选定后本文件转 `SEALED` 并交 Qoder 复核，pilot 才可开跑一题。**
