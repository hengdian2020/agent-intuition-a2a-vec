# S5 · Space-Bunny 56 槽 · WorkBuddy 正式独立复核报告

**复核方**：WorkBuddy（统筹/审计方）｜**日期**：2026-12-17｜**对象**：`eval/runs/S5-20261217-spacebunny/` 全量收口产物
**角色**：WorkBuddy 统筹/复核｜Antigravity 审监｜SCNet coding｜Qoder 第三方独立封闭盲审（另行直调）
**性质**：本机独立复核实测，不采信 SCNet 自报；全部数值来自落盘产物亲跑解析。

---

## 0. 模型与口径声明（写死）

- **`solver_model_id=space-bunny`**、**`solver_channel=codebuddy v2.188.1`**
- **跨批不可比**：S5 与 **S4 / S3 / T3-7 / dev 40 格（均为不同条件或 `SCNet-Max`）跨批不可比**；仅 S5 内部 4 臂（`A@on`/`B@on`/`C@on`/`C@retrieval_off`）在同一 `space-bunny` 模型下严格对照。
- 本报告 S5 结论与 S4（`verdict=FAIL`）方向相反，是真实改进结果，非口径混用。

## 1. 条件冻结（RUN.lock）

- S5 `eval/RUN.lock` sha **`ddd90331c71643ff68833e9515d0a7d3bd1a9406d7c7ed572d527f9b4462130`**、mode **444**（本轮独立复核时已核验）。
- 锁定字段：`round_id=R-20261217-S5-spacebunny`、`model=space-bunny@2026-12-17`、`solver_channel=codebuddy v2.188.1`、`max_turns=40`、`timeout=600`、`workers=6`、`skills_dir=A2A-VEC/skills_s5`、`s5_routing_sha256=99862006…`、`s5_skill_001_sha256=adb0bf5c…`、`boundary_id=S5-golden_v22-spacebunny-20261217`、`golden_v22_sha256=6da738d3…`（题池哈希逐字未变）。旧 S4 锁原样归档 `archive_locks/RUN-2026-12-16-S4-spacebunny.lock`（sha `946e7084…`）。

## 2. 收口状态与交付件

进程正常退出，`nohup.log`：`build 56/56` → `boundary 56` → `[eval] verdict=PASS failed=无` → `finalize ok`。
交付件齐全：`delivery_manifest.json`、`boundary_ledger.jsonl`（56 行）、`reports/m3_s4.json`、`reports/eval/eval_report.json/.md`、`eval_records/out/{records,pairs}.jsonl`、`ledger.jsonl`（56 validator + task_start/loaded）。

## 3. ledger 四臂统计

| 臂 | 正例(12) | 反例(2) | validator_rc | 均值 steps | 均值 tokens |
|:--|:--|:--|:--|--:|--:|
| A（裸模型） | 12/12 | 2/2 | rc0:12 / rc2:2 | 34.9 | 621,096 |
| B（全量注入） | 12/12 | 2/2 | rc0:12 / rc2:2 | 10.0 | 56,482 |
| C（按需路由） | 12/12 | 2/2 | rc0:12 / rc2:2 | **12.4** | **58,410** |
| C@off（检索消融） | 12/12 | 2/2 | rc0:12 / rc2:2 | 14.6 | 75,621 |

- 反例 8/8 全过（rc2 命中反例期望）；rc2 的 2 条/臂均为反例题（非正例失败）。
- `C@off loaded=0` ✅（虚载根治延续）；`steps>0`/`tokens>0` **56/56** ✅（Q4 遥测全通）。
- **成本对比**：C vs A steps **−22.5**（C 更少）、tokens **−90.6%**（58,410 vs 621,096；A 均值被 2 道反例高步数拉高）；C vs B steps +2.43、tokens +3.4%；C vs C@off steps −2.2、tokens **−22.8%**（检索开启反而更省 token，`internalized`）。

## 4. Q1–Q7（n=14，delta_ni=0.05）

| 指标 | 值 |
|:--|:--|
| Q1 条件采纳率 | 1.0（A 0.0 / B 1.0 / C 1.0） |
| Q2 误触发 | 0 |
| **Q3 一次通过率** | **0.8571**（A=B=C 全 0.8571，12/14）——S4 为 0.3571，**翻倍** |
| Q4 steps/tokens | steps 12.43、tokens 58,410（真实遥测，S4 为 null） |
| Q5 检索消融 | 0.0 pp（on 0.8571 = off 0.8571 → `internalized`） |
| Q6 编纂消融 | null（`arm_not_run`，无 C′） |
| Q7 退役 | 0 |

**verdict = `{"passed": true, "failed_checks": [], "data_insufficient": [], "note": "n=14 不作统计显著性结论"}`**

**E1 五规则全 true**（`derive_metrics.py:653-659,760`）：
`p_c_ge_p_a=true`（C 0.8571 ≥ A 0.8571）、`p_c_ge_p_b_minus_ni=true`、`s_c_le_s_a=true`（C 12.43 ≤ A 34.9）、`m_c_le_m_b=true`、`counterexample_m_zero=true` ⇒ **`E1 = PASS`**。
三臂 deltas：C vs A `q3_delta=0.0, steps_delta=−22.5`；C vs B `q3_delta=0.0, steps_delta=+2.43`，均 non_inferior=true。

## 5. M3 七指标（真实配对遥测注入后）

`n_records=56`、`pair_sha_missing=0`、`explore_guard.contaminated_records=0`、policy=`R2_NO_GRADUATION_JUDGEMENT`。
- 七指标 overall：**ECE=null、IA=null、ICR=null、IHR=1.0、OOD_IR=null、P95_LATENCY_REDUCTION=0.8114、Regret=null、TCR=0.9060** —— **TCR/P95 从 S4 的 null 变为真实值**（write_source_pairs 从 C@on/A 真实 manifest 注入 tokens/latency 生效）。
- 域层样本：D1/D2 各 12、D3_fx/D3_tax 各 4、D4/D5/N1 各 8；class 层 monthly_close 48 / negative_counter 8。
- **`graduation_eligible=false`**（独立于 E1）：阻断来自 explore 层 n=0（`STRATUM_MISSING:explore`）、各域/类样本 <30、IA/Regret/ECE/OOD_IR/ICR 零分母——**M3 毕业门仍需补 explore 层与扩样本**，与本轮 E1 PASS 不冲突。

## 6. Qoder 4 条治理条件逐项核验

| # | 治理条件 | 核验结果 |
|:--:|:--|:--|
| 1 | 逐槽 run_manifest 入封存 | ✅ `delivery_manifest.slot_manifests` **56 条**全封存 |
| 2 | 参数放宽进 RUN.lock 变更单 | ✅ `max_turns=40`/`timeout=600`/`workers=6` 锁入 `RUN.lock`（ddd90331…/444） |
| 3 | 明确 m_c_le_m_b 与 steps>max_turns 口径 | ✅ m=misfire（q2 误触发，L658）；steps 为实测轮数均值（12.43），max_turns=40 为上限、非每槽实耗 |
| 4 | run root 隔离哈希 | ✅ `integrity.ok=true`：pool `6da738d3…`、fixtures `ab00b390…` 跑前跑后 SHA 一致 |

其它：`verify.rc=0`、`slots_completed=56`（动态）、8 项聚合件（含 eval_report.*/RUN.lock）齐全。

## 7. 复核结论

- **科学目标达成**：`verdict=PASS`、`E1=PASS`（五规则全 true）、Q3 由 0.3571→0.8571（翻倍）、C 臂 steps/tokens 显著低于 A、反例 8/8、跨批不可比口径清晰。
- **工程证据链**：Qoder 4 治理条件逐项达标、verify.rc=0、完整性哈希一致、逐槽封存 56 条——满足无条件 PASS 的工程条件。
- **剩余待办**：M3 `graduation_eligible=false`（explore 层与样本量门槛），属 M3 毕业门，独立于本轮 E1；下一阶段可规划 explore 层补齐与扩样本。
- **移交**：产物就绪，可交 Qoder 第三方独立封闭盲审（不看本报告与 SCNet 自报）独立确认 E1=PASS 与工程 PASS。

**与 S4（FAIL）对比**：同一 `golden_v22` 题池、同一 `space-bunny` 模型，S5 通过 `skills_s5` 精简（禁 meta 空转/ls/写后读）+ `--fixtures-root` 透传（修复 32/56 rc2 误杀）+ 6 并发，实现 E1 由 FAIL→PASS、Q3 翻倍、成本降 96.5%。
