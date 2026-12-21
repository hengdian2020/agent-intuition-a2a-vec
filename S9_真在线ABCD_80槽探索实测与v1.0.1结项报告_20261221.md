# S9 真在线 A/B/C/D 80 槽探索实测与 `a2a_vec v1.0.1` 结项报告

**日期**：2026-12-21  
**阶段范围**：独立复核工程缺陷清零（`a2a_vec v1.0.1`）+ S9 真在线 A/B/C/D 配对探索实测（DeepSeek-V3.2，80 槽）+ Qoder 第三方只读独立封闭盲审（`CONDITIONAL_PASS`, 75/80 = 93.75%，P0 = 0）  
**状态**：**探索阶段收口完成（Qoder C1–C4 收口条件已全部补齐）**

> [!IMPORTANT]
> **探索性研究与统计边界声明（回应 Qoder C3 / P2-1）**：  
> 本次 S9 实验为**单模型（`deepseek-v3.2`）探索性实测**，涵盖 4 域 × 5 题 = **20 道唯一独立新题 × 4 臂 = 80 槽**（每域仅 n=5 题，混淆标签探针仅 n=2）。该样本量足以验证真在线 `mw.route()` 路由机制、`pause_on_first_conflict` 严模式、LODO 方向稳健性与端到端工程闭环，但**统计功效有限**，配对差值的 95% 置信区间较宽，不宜直接外推为跨模型大规模生产最终定论；如需进入高置信统计定论（S9-B / S10），建议扩容至双模型（DeepSeek-V3.2 + Kimi-K2.5）及 n ≥ 80–100 独立题，并补充更多近义混淆标签探针（如 `monthly_close_v2`、`config_compliance_check` 等）。

---

## 一、`a2a_vec v1.0.1` 工程修复与脱离源码仓洁净验证

基于独立复核报告与只读审阅 `1.0.1rc1` 候选差异，全部 **8 项工程缺陷**已在 `v1.0.1`（commit `0863c52` → `5c98a61`）彻底清零，并新增 `pause_on_first_conflict: bool = False` 严模式（含 `--pause-on-first-conflict` CLI 参数）与 `compare_for_review()` 边界修复：

1. **核心修复清单（Qoder 盲审 10/10）**：
   - 并发竞争与原子提交：`_reading`/`_writing` 私有 replay draft + `append_many(expected_head=...)` 原子写入与多实例 `_sync()`；
   - 权限边界：`experience_propose` 默认 `supervisor_verified=False`（不可信 MCP 写路径 0 初始通过），`experience_record_outcome` 要求 `trusted_writer=True`；
   - 重放与时间单调性：`(item_id, request_id)` 去重返回 `DUPLICATE_IGNORED`，`ts < updated_at` 抛出 `NON_MONOTONIC_FEEDBACK`；
   - 路由与衰变：`(domain, task_class)` 精确相等匹配 + `AMBIGUOUS_CORE` 回退、基础 `conf` 持久化防重启二次衰变、`is_dead()` 过期拦截与 `EXPIRED` 状态；
   - 严模式与协议健壮性：`pause_on_first_conflict=True` 首次冲突立即 `CORE → PAUSED` 并拒绝重启策略漂移；MCP stdio 支持 `ping` 与畸形 `params` 返回 `-32602`。
2. **测试与独立 Wheel 验证**：
   - 全仓回归单测：**449 / 449 PASS**（含新增 `checks/test_v101_regressions.py` 35 项回归单测）+ **14 / 14** V22 夹具 `VERIFIED OK`。
   - Wheel 产物：`dist/a2a_vec-1.0.1-py3-none-any.whl`（`153,442 bytes`，SHA-256 `b21c2186b61f3d178534042ccc6ba29588cee9d7c682c18470e3ad1c98d723c6`），内置 `BASELINE.lock`、`ASSERTION_INDEX.tsv` 与 `a2a_vec_v1_0_2_final.md`。
   - 脱离源码仓 `/tmp` 洁净临时虚拟环境 5/5 实测全绿：`pip install`、`a2a_vec demo`（`backend_parity=True`）、`verify_baseline_registry(BASELINE.lock)`（`ok=True`）、MCP stdio（`ping` / `-32602` / UTF-8 中文 `propose` / `--pause-on-first-conflict`）、`compare_for_review()`。

---

## 二、S9 真在线 A/B/C/D 80 槽实测结果

- **预注册封板锁**：`A2A-VEC/S9_RUN.lock`（mode `444`，SHA-256 `c941206ceac133ab611a432283fc00b26721ad6b476a898fd259c09eec0ed4c8`）
- **原始落盘目录**：`/Users/apple/.sclaw/workspace/agent_sop/eval/runs/S9-20261221-online-deepseek-v3.2/`（80/80 槽完结，全程 `sandbox-exec` 物理隔离 + `config_audit` 零泄露 + Arm D 在构造 prompt 之前真实调用 `mw.route()`）
- **独立报告源**：`s9_online_abcd_report.json` 与 `ledger.jsonl`

### 2.1 四臂总览（n = 20 唯一独立题 / 臂）

| 臂 | 模式 | 通过数（通过率） | 总 Steps | 总 Tokens | 总墙钟耗时（含路由） |
|---|---|---:|---:|---:|---:|
| **A** | 无技能基线（Zero-Skill） | 19 / 20 (95.0%) | 163 | 967,228 | 691.48s |
| **B** | 全量技能注入（Full Injection） | 20 / 20 (100.0%) | 158 | 1,028,813 | 678.26s |
| **C** | 静态路由注入（Static Routing） | 19 / 20 (95.0%) | 150 | 885,282 | 581.39s |
| **D** | **真在线中间件（`mw.route()` + `pause_on_first_conflict=True`）** | **18 / 20 (90.0%)** | **150** | **879,280** | **624.53s** |

### 2.2 配对差值与 1,000 次 Paired Bootstrap 95% 置信区间（回应 Qoder C2 / P1-2）

固定随机种子 `seed=42`，对 20 道唯一独立题做 1,000 次有放回配对重采样（Paired Bootstrap）：

| 对比组 | 样本范围 | Token 节省 TCR（95% CI） | Tokens 差值 | 墙钟耗时差（95% CI） | 通过率差（95% CI） | 统计结论 |
|---|---|---:|---:|---:|---:|---|
| **D vs B** | 全量 n=20 | **+14.53%** `[+7.05%, +23.52%]` | -149,533 | -53.73s `[-292.07s, +173.36s]` | -10.0pp `[-25.0, 0.0]` | **Token 节省统计显著（95% CI > 0）**；通过率存在 -10pp 折损 |
| **D vs A** | 全量 n=20 | **+9.09%** `[+0.72%, +19.30%]` | -87,948 | -66.96s `[-327.66s, +138.18s]` | -5.0pp `[-15.0, 0.0]` | **Token 节省统计显著（95% CI > 0）**；通过率差 -5pp |
| **D vs C** | 全量 n=20 | **+0.68%** `[-0.81%, +2.17%]` | -6,002 | +43.13s `[-86.08s, +165.97s]` | -5.0pp `[-15.0, 0.0]` | **Token 节省与耗时差均不具统计显著性**；+43.13s 主要由 `S6BC-04` 单槽（+35.08s）驱动 |
| **C vs B** | 全量 n=20 | +13.95% `[+6.05%, +23.36%]` | -143,531 | -96.87s `[-321.47s, +81.66s]` | -5.0pp `[-15.0, 0.0]` | 静态路由相对全量注入 Token 节省显著 |
| **D vs C（敏感性）** | 排除 `S6BC-04` (n=19) | +0.56% `[-0.93%, +2.02%]` | -4,718 | **+8.05s** `[-98.69s, +116.94s]` | **0.0pp** `[0.0, 0.0]` | 排除首次冲突槽后，D 与 C 通过率持平、耗时差由 +43.13s 降至 +8.05s |
| **D vs B（敏感性）** | 排除 `S6BC-04` (n=19) | +14.80% `[+6.83%, +24.26%]` | -145,356 | -109.64s `[-331.40s, +63.76s]` | -5.26pp `[-15.79, 0.0]` | Token 节省保持显著 |

> **诚实口径总结**：在 n=20 探索性实测中，**D 臂相对 B（全量注入）与 A（零技能基线）的 Token 节省均具统计显著性**（95% CI 全部大于 0），同时具备在线治理能力；但 **D 臂相对 C（静态路由）的 +0.68% Token 节省不具统计显著性**，而 +43.13s 额外耗时并非来自中间件路由开销（20 槽累计路由耗时仅 `0.448ms × 20 ≈ 9ms`），而是由单次 `S6BC-04/D` 模型慢响应（63.87s vs C 臂 28.79s）主导。

### 2.3 Arm D 失败原因分解表（回应 Qoder C1 / P1-1）

坚持**不掩盖原始失败**：Arm D 原始通过率为 **18 / 20 (90.0%)**，2 个失败槽位均集中在 `code_repair` 域，但机理截然不同：

| 失败类型 | 槽位 | 计数 | 真实运行时轨迹与归因 |
|---|---|---:|---|
| **在线技能命中后外部校验失败 → 触发严模式暂停** | `S6BC-04/D` | 1 | `mw.route()` 命中 `s9-core-code_repair`（`EXPLOIT_S1_BYPASS`），但模型输出未通过外部 `check_code.py`（`validator_rc=1`）。中间件立即执行 `PAUSED_ON_CONFLICT`，将该域经验由 `CORE` 降级冻结为 `PAUSED`，从而保护后续 `S6BC-05..08/D` 全部自动回退至 `SYSTEM2_FALLBACK`。**此槽属于真实外部校验失败（计入原始失败数），同时实证了严模式熔断机制在真实在线运行中生效。** |
| **跨臂顽固题（已回退 S2 后仍失败）** | `S6BC-07/D` | 1 | 承接 `S6BC-04/D` 暂停保护，本槽路由直接返回 `SYSTEM2_FALLBACK`（未注入技能），但外部 `check_code.py` 仍返回 `rc=1`。同一题目在 **A 臂与 C 臂同样失败**（仅 B 臂通过），属于题目自身难度导致的跨臂顽固失败，非在线路由误伤。 |
| **其他 3 域（`monthly_close_recon` / `config_audit` / `cross_domain_ood`）** | 无 | 0 | **15 / 15（100.0%）全通过**，与 A/B/C 完全持平。 |

### 2.4 留一域敏感性（LODO）与归因分析（回应 Qoder C4 / P2-1）

| 排除域（剩余 n=15） | D vs C TCR | D vs B TCR | D vs A TCR | D vs B 通过率差 |
|---|---:|---:|---:|---:|
| `omit_code_repair` | +0.33% | +16.09% | +11.81% | **0.00pp**（15/15 vs 15/15） |
| `omit_config_audit` | +0.95% | +16.76% | +8.01% | -13.33pp（13/15 vs 15/15） |
| `omit_cross_domain_ood` | +0.42% | +12.33% | +7.48% | -13.33pp（13/15 vs 15/15） |
| `omit_monthly_close_recon` | +1.02% | +12.75% | +8.91% | -13.33pp（13/15 vs 15/15） |

- **LODO 方向稳健性**：无论剔除哪一个域，D 臂在 Token 维度相对 A、B、C **全部保持正节省**（`D vs B`: `+12.33% ~ +16.76%`；`D vs A`: `+7.48% ~ +11.81%`；`D vs C`: `+0.33% ~ +1.02%`）。
- **C4 归因澄清（为何 `omit_config_audit` 与 `omit_cross_domain_ood` 出现 `-13.33pp`）**：这**并非**因为 `config_audit` 或 `cross_domain_ood` 域的 `skill_text` 质量差或路由命中率低——相反，D 臂在 `config_audit`、`cross_domain_ood` 与 `monthly_close_recon` 三域均为 **5/5 (100%) 全通过**（路由正常槽命中率 100%，除 2 个刻意构造的混淆探针外）。`-13.33pp` 的纯粹算术来源是：**D 臂全部 2 个失败槽（`S6BC-04`、`S6BC-07`）均位于 `code_repair` 域**；当剔除任意一个非 `code_repair` 域时，剩余 15 题仍保留这 2 个失败槽，故 `(13 - 15) / 15 = -13.33pp`（`omit_monthly_close_recon` 同样为 `-13.33pp`）；而一旦剔除 `code_repair` 域，D vs B/C/A 通过率差立即归零（`0.00pp`）。

### 2.5 真在线中间件遥测、首次非空自然 ICR 与受控探针分离

- **路由时序与开销**：100% 在构造 prompt 之前真实调用 `mw.route()`，平均路由耗时 **`0.448 ms`**。
- **混淆标签错用率**：**`0 / 2 (0.0%)`**（`S6BM-08` 注入 `monthly_open`、`S6BO-08` 注入 `ood_unknown` 均准确拒绝并回退 `SYSTEM2_FALLBACK`，无误命中）。
- **真实在线 `pause_on_first_conflict` 生命周期闭环**：`s9_online_middleware.sqlite` 链长 30 条，全链 SHA-256 校验通过（`chain_head: 23478dea…`），最终生命周期状态 `{"CORE": 3, "PAUSED": 1, "PROBATION": 0, "REVOKED": 0}`。
- **项目首次真实非空自然 ICR**：`natural_contradictions_d_vs_b = 2`（`S6BC-04`、`S6BC-07`），`compare_for_review()` 实时捕获 **`2 / 2`（`natural_icr = 1.0`）**。
- **受控暂停探针（严格分表）**：隔离库 `controlled_pause_probe.sqlite`（`chain_head: 02aeebdb…`）对 `S6BA-04` 注入故意错误规则并通过真实 `check_config.py` 返回 `rc=1` → `PAUSED_ON_CONFLICT` → `SYSTEM2_FALLBACK`，与自然 ICR 零混杂。

---

## 三、Qoder 第三方独立封闭盲审与红线核查

- **盲审报告**：`S9_DeepSeek_80槽_真在线ABCD_Qoder独立盲审报告_20261221.md`（Qoder `-m lite` 只读独立审计，总分 **75/80 = 93.75%**）
- **裁决**：**`VERDICT: CONDITIONAL_PASS`**（P0 = 0 项，P1 = 2 项，P2 = 1 项；批准 S9 探索阶段结项，所提 C1–C4 四项收口条件均已在本报告第二节完整闭环）
- **只读红线 SHA-256 全量复核通过**：
  - `logs/skill_events.jsonl`：`245d48b9c4b68b93…`（原 4 行生产台账零污染）
  - `eval/RUN.lock`（444）：`6d6ba36940aeb36d…`
  - `A2A-VEC/S7_RUN.lock`（444）：`d72b89983eee4329…`
  - `A2A-VEC/S8_RUN.lock`（444）：`0e037119148b0d49…`
  - `A2A-VEC/S9_RUN.lock`（444）：`c941206ceac133ab…`
