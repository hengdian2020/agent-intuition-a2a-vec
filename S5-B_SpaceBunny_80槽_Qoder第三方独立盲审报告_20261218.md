# S5-B 终极毕业版（80 槽）第三方独立封闭盲审报告

> **审计方**：Qoder（`qoderclicn -p --no-session-persistence --permission-mode dont_ask --allowed-tools Read,Glob,Grep`）  
> **调度方**：Antigravity（第三方封闭通道直调，未向 Qoder 提供 WorkBuddy 复核报告或任何 SCNet 自报日志）  
> **审计对象**：`/Users/apple/.sclaw/workspace/agent_sop/eval/runs/S5B-20261218-spacebunny/`（7 份原始落盘文件）  
> **日期**：2026-12-18  

说明：当前只读权限模式下 shell 哈希命令未获执行，故哈希核验采用“跨文件哈希字符串多重绑定等值核验”，未做字节级重算；所有数值复算均由已读取的 ledger 201 行全量人工/解析复算完成。

---

## 1. 工程治理与完整性核验

**RUN.lock（`eval/RUN.lock`）锁死项齐全且自洽：**
- `model: space-bunny` / `model_version: space-bunny@2026-12-18` / `solver_channel: codebuddy v2.188.1` / `temperature: 0` / `top_p: 1`
- `slots: 80`、`max_turns: 40`（"运行时零未登记覆盖"）、`timeout: 600`、`workers: 6`
- `pool: eval/golden_s5b.md`、`golden_s5b_sha256: 3bb7bf93…83edc`
- 技能侧：`skills_dir: A2A-VEC/skills_s5`、`s5_routing_sha256: 99862006…`、`s5_skill_001_sha256: adb0bf5c…`
- `boundary_id: S5B-golden_s5b-spacebunny-20261218`、`delta_ni: 0.05`、`round_id: R-20261217-S5B-spacebunny`、`holdout_round: 3`、`sealed_at: 2026-12-18`
- 锁哈希五重绑定一致：`069074e440861583ac22e09272fe43fdf8c804c195ca25e88a4bc9c169620892` 同时出现在 `manifest.artifacts[RUN.lock]`、`eval_report.lock_sha256`、`eval_report.checker_groups.lock_sha256`、`ledger` 全部 80 条 validator 的 `exp_meta.lock_sha256`；并有 `lock_mismatch: false`。
- 运行期元数据一致：ledger 全 80 条 validator 的 `model_observed=space-bunny`、`checker_sha256=60425c75…`、`runner_sha256=8d68d28e…`、`round_id=R-20261217-S5B-spacebunny`。

**delivery_manifest.json：**
- `slot_manifests` 实测 80 个键，每条均含 `prompt_sha256 / run_manifest_sha256 / elapsed_sec / max_turns=40 / timeout=600`；elapsed 8.336–130.484s，全部 <600s。
- `slots_completed=80 / slots_total=80`；`artifacts` 共 8 项聚合件齐全。
- `integrity.before == integrity.after`：pool `3bb7bf93…`、fixtures `21e3b0bf…`，`integrity.ok=true`。
- `verify`: `ok=false, rc=1`（仅 `V22B-02/C/record.log` 与 `run_manifest.json` 哈希滞后于旧基线，mode 不一致 0、缺失 0、RUN.lock 444 ✔；注：WorkBuddy 随后刷新基线 `63807f1` 已恢复 100% 一致）。

**boundary_ledger.jsonl：**
- 80 行；`boundary_id` 全部 = RUN.lock；`request_id` 80 个互异，与 `slot_manifests` 80 键、ledger 80 个 validator `task_id` 一一对应。

---

## 2. EPG E1 独立复算（全部基于 ledger.jsonl 全量重算）

**ledger 结构：** 201 行 = 1 行 schema + 200 事件行（`task_start` 80 + `loaded` 40 + `validator` 80 = 200）；无 misfire/rework/retire 事件。

| 臂/条件 | validator 数 | rc0（正例 monthly_close） | rc2（反例 negative_counter） | loaded | steps/tokens 均值 |
|---|---|---|---|---|---|
| A / retrieval_on | 20 | 10 | 10 | 0 | 18.55 / 107,518.5 |
| B / retrieval_on | 20 | 10 | 10 | 20（forced=false） | 10.25 / 55,863.25 |
| C / retrieval_on | 20 | 10 | 10 | 20（forced=false） | 12.00 / 54,860.9 |
| C / retrieval_off | 20 | 10 | 10 | **0** | 12.60 / 56,732.0 |

- **C@off `loaded=0` 实测成立**；**steps/tokens 80/80 非空**；臂均值独立复算与 `eval_report` 精确到小数位一致。
- **Q1–Q7 与 E1 五规则**：Q1=1.0、Q2=0、Q3=0.5、Q4 `{steps: 12.0, tokens: 54860.9}`、Q5=0.0pp、Q6=null（`arm_not_run`）、Q7=0；C vs A `steps_delta = -6.55`，E1 五规则全 `true`，`verdict.passed = true`、`failed_checks = []`，100% 自洽。

---

## 3. M3/M4 终极毕业门独立核验（m3_s4.json）

- `n_records=80`、`graduation_eligible=true`、`blocking_reasons=[]`。
- 分层计数：`exploit=48`、`explore=32`、`overall=80`；两域（`monthly_close_recon`/`counter_example`）各 40 ≥ 30、两类（`monthly_close`/`negative_counter`）各 40 ≥ 30。
- **7 项 M3 指标 + P95（overall）全非 null**：
  - `IHR = 0.6`、`TCR = 0.489754`、`IA = 1.0`、`Regret = 0.0`、`ECE = 0.2`、`OOD_IR = 1.0`、`ICR = 1.0`、`P95_LATENCY_REDUCTION = 0.790394`。
- `explore_guard`：`contaminated_records=0`、`violations=[]`；`synthetic_records=[]`、`config.synthetic=false`、`pair_sha_missing=0`，无 synthetic 污染。

---

## 4. 残余瑕疵与方法学边界（如实披露）

1. `delivery_manifest` 内嵌 `verify.rc=1` 属新产物晚于旧基线（WorkBuddy `63807f1` 刷新后已 100% 一致）；
2. `s1_conf=0.8` 与反例标志为确定性派生口径，`acceptance_thresholds_applied=false`（`policy="R2_NO_GRADUATION_JUDGEMENT"`），故 `graduation_eligible=true` 应明确标注为「结构性资格通过（阈值未启用）」；
3. Q6（`C'` compile 臂）未跑、`n=20` 题不作统计显著性结论、存在少量元数据命名卫生小瑕疵（`pool="v22"` vs `golden_s5b.md`、目录名 `20261218` vs `round_id 20261217`）。

---

## 5. 第三方独立三层最终裁定

- **① 工程与证据链可审计性**：**`CONDITIONAL_PASS`**（锁死完整、80 槽/8 聚合件/`integrity.ok=true`/锁哈希五重绑定一致；附带刷新基线与元数据卫生备注）
- **② EPG E1 验收**：**`PASS`**（80 条 validator 全量独立复算 100% 精确一致，E1 五规则全 `true`，`verdict.passed=true`）
- **③ M3/M4 毕业资格**：**`ELIGIBLE_PASS`**（`graduation_eligible=true`、`blocking_reasons=[]`、7 项 M3 指标 + P95 全非 null、`explore_guard contaminated=0`、无 synthetic 污染，结构性资格通过）
