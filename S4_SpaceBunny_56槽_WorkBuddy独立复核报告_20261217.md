# S4 · Space-Bunny 56 槽 · WorkBuddy 正式独立复核报告

**复核方**：WorkBuddy（统筹/审计方）｜**日期**：2026-12-17｜**对象**：`eval/runs/S4-20261216-spacebunny/` 全量收口产物
**角色**：WorkBuddy 统筹/复核｜Antigravity 审监｜SCNet coding｜Qoder 第三方独立封闭盲审（另行）
**性质**：本机独立复核实测，不采信 SCNet 自报；所有数值来自落盘产物亲跑解析。

---

## 0. 模型与口径声明（写死，不可省略）

- **`solver_model_id=space-bunny`**
- **`solver_channel=codebuddy v2.188.1`**
- **⚠ 跨批不可比**：模型变更为 `space-bunny` 后，本轮 S4 与 **T3-7 / dev 40 格（`SCNet-Max`）跨批不可比**——不得跨池比较首过率/采纳率/轮次/token 等指标；**仅 S4 内部 4 臂（`A@on`/`B@on`/`C@on`/`C@retrieval_off`）在同一 `space-bunny` 模型下严格对照**。
- 证据等级：本报告全部数据由 WorkBuddy 本机独立解析落盘产物得出。

## 1. 收口状态与交付件

- 跑批进程正常退出；`nohup.log` 尾部全链路：`build records=56 pairs=56` → `boundary append=56 total=56` → `s4-wire loaded=56` → `[eval] verdict=FAIL failed=E1` → `finalize ok`。
- 交付件齐全：`delivery_manifest.json`（19 行）、`boundary_ledger.jsonl`（**56 行**）、`reports/m3_s4.json`（242 行）、`reports/eval/eval_report.json`（322 行）、`eval_report.md`（70 行）、`eval_records/out/{records,pairs}.jsonl`（各 56）。

## 2. Q1–Q7 精确数值（`eval_report.json`，round=`R-20261216-S4-spacebunny`，n=14，delta_ni=0.05）

| 指标 | 值 | by_arm |
|:--|:--|:--|
| Q1 条件采纳率 | 1.0 (14/14) | A 0.0 / B 1.0 / C 1.0 |
| Q2 误触发 | 0 (0/14) | A 0 / B 0 / C 0 |
| Q3 一次通过率 | 0.4286 (6/14) | A 0.3571 / B 0.2857 / C 0.4286 |
| Q4 steps/tokens | null / null | 未知（steps_tokens=unknown） |
| Q5 检索消融差 | **14.3 pp** | C on 0.4286 vs off 0.2857 → `retrieval_dominant` |
| Q6 编纂消融差 | null | `arm_not_run`（C′ 未跑） |
| Q7 退役计数 | 0 (0/14) | A 0 / B 0 / C 0 |

**四臂 Q3**：A 0.3571、B 0.2857、C 0.4286、C@off 0.2857。
**三臂对照**：C vs A `q3_delta_pp=+7.1`、C vs B `+14.3`，均 non_inferior=true；规则 `p_c_ge_p_a=true`、`p_c_ge_p_b_minus_ni=true`、`counterexample_m_zero=true`、`s_c_le_s_a=null`（steps 缺失）。
**Q6/编纂消融**：`insufficient`（C′ 未运行），与 v4 口径"无 C′"一致。

**verdict = `{passed:false, failed_checks:['E1'], data_insufficient:[], e1_unassessable:false}`**
- note 原文：E1（原 C1）不成立 ⟹ 整体回滚到上一版技能库，不得靠调路由描述复活；n=14 本轮不作统计显著性结论。
- **E1 触发 FAIL 原因**：检索消融 Q5=14.3pp 判 `retrieval_dominant`——即 C 臂相对 C@off 的优势主要来自检索，而非技能内容本身；按预注册判据，这构成对"技能内容有效"声明的否证（C2/E1 不成立），故整体 verdict FAIL。这是如实实验结果。

`verdict_rc_by_arm`：A {rc0:5,rc2:8,rc3:1}、B {rc0:4,rc2:8,rc3:2}、C {rc0:6,rc2:8}、C@off {rc0:4,rc2:8,rc3:2}。

## 3. M3 七指标（`reports/m3_s4.json`）

- `n_records=56`、`record_schema=a2a_vec.eval_record/1`、`graduation_eligible=false`、`policy=R2_NO_GRADUATION_JUDGEMENT`、`acceptance_thresholds_applied=false`、`explore_guard.contaminated_records=0`、`pair_sha_missing=0`。
- 七指标 overall：ECE=null、IA=null、ICR=null、**IHR=1.0**、OOD_IR=null、P95_LATENCY_REDUCTION=null、Regret=null、TCR=null。
- `blocking_reasons`（ graduation 受阻）：`STRATUM_MISSING:explore`；域样本不足 D1(12<30)、D2(12<30)、D3_fx(4<30)、D3_tax(4<30)、D4(8<30)、D5(8<30)、N1_counter_example(8<30)；类样本不足等（min_samples_per_*=30 未满足）。
- `zero_denominator`：exploit 下 TCR/IA/Regret/ECE/OOD_IR/ICR 为零分母；explore 下含 IHR 亦零分母；`zero_denominator_policy`=overall recomputed from pooled clean records、per-stratum None 不插补不传播、仅 overall None 阻断。
- **如实结论**：样本量（14 题/56 槽）不足以支撑 M3 七指标的统计判定，多数指标 null；IHR=1.0 为天花板值。`graduation_eligible=false` 与 E1=FAIL 一致——**不满足毕业/放行条件**。

## 4. 四臂通过率（expect 口径：12 正例 rc==0、2 反例 rc!=0）

| 臂 | 正例通过 | 反例通过 | 合计 | rc 分布 |
|:--|:--|:--|:--|:--|
| A | 5/12 (42%) | 2/2 (100%) | 7/14 | rc0:5 / rc2:8 / rc3:1 |
| B | 4/12 (33%) | 2/2 (100%) | 6/14 | rc0:4 / rc2:8 / rc3:2 |
| C | 6/12 (50%) | 2/2 (100%) | 8/14 | rc0:6 / rc2:8 |
| C@off | 4/12 (33%) | 2/2 (100%) | 6/14 | rc0:4 / rc2:8 / rc3:2 |
| **总计** | **19/48** | **8/8** | **27/56 (48.2%)** | — |

反例 8/8 全过（rc1 expect 补丁生效）；C(50%) > A(42%) > B/C@off(33%)。

## 5. boundary_ledger 与 records/pairs 对齐

- 56 行，键 `{request_id, boundary_id, boundary_version, boundary_manifest_sha256, source_sha256, captured_at}`。
- `records.jsonl`=56、`pairs.jsonl`=56；`boundary∩records=56`、boundary-only=0、records-only=0（**request_id 100% 对齐**）。
- `boundary_id` 唯一数=1（本轮单一边界，符合"新增边界追加新行、当前仅一条边界"预期）；复合键 `(request_id,boundary_id)` 去重生效（此前 Bug 修复）。

## 6. 全 56 槽 manifest 核查

- `isolation_ok=True`：**56/56**（imap-smtp 草稿冲突已在 09:00 后重拉消除，本轮全绿）。
- `model=space-bunny`：**56/56**（模型标识一致，无混用）。
- `max_turns` 分布：40 → **48 槽**、60 → **6 槽**（最后 6 槽 V22-13/C,off + V22-14 四臂，透明披露）、None → **2 槽**（V22-01/A、V22-01/B 为最早冒烟槽，manifest 早于 max_turns 字段加入，实际用默认 24）。
- `timed_out` 标记：**1 槽** = `V22-02/C@retrieval_off`（早期 rc=-9 超时样本，透明披露；该槽最终在后续续跑中以 recorded 落盘）。
- 默认签批值仍 24（`DEFAULT_MAX_TURNS=24` 未改），40/60 均为运行时显式覆盖。

## 7. R1–R3 与红线

- **R1**：`EvalRecord(` 非测试唯一构造点 = `a2a_vec/m3/record_loader.py:141`（计数 1）✅
- **R2**：真实入口 `derive_metrics.py:1125/1130` 调用 `load_eval_records` ✅；反例/篡改负例证据见前序验收。
- **R3**：静态单入口证据（loader + CLI + derive_metrics 入口）成立。
- **红线**：生产台账 `245d48b9c4b68b93…` 未变；`RUN.lock` `946e7084…`/**444**；`golden_v22` `6da738d3…` 未变；git 干净（HEAD 见 commit）。

## 8. 复核结论

- **工程层**：56/56 槽完整自动收口、交付件齐全、isolation 56/56 全绿、模型标识一致、boundary 与 records/pairs 100% 对齐、R1–R3 成立、红线无污染 ⇒ **工程执行干净、可审计**。
- **实验结论层**：`verdict=FAIL(E1)`、`graduation_eligible=false`、M3 七指标多数 null/样本不足——按预注册判据本轮**不满足毕业/放行**，须回滚到上一版技能库，不得靠调路由描述复活。n=14 不作统计显著性结论。
- **移交**：工程产物已就绪，可移交 **Qoder 第三方独立封闭盲审**（不看本报告结论与 SCNet 自报，直接盲审原始 56 槽产物/报告/锁/台账），独立确认 E1 判定是否成立。

**最后 6 槽 `--max-turns 60` 与 `V22-02/C@off` 超时样本已在本报告透明披露。**
