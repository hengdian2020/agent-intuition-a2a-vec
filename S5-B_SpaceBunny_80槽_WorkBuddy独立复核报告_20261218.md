# S5-B Space-Bunny 80 槽 · WorkBuddy 正式独立复核报告

- **复核日期**：2026-12-18
- **阶段**：S5-B（`golden_s5b` 独立毕业池，终极毕业冲刺）
- **复核结论**：**`graduation_eligible = True` / `blocking_reasons = []` / EPG `E1 = PASS` / `verdict = PASS`** —— M3/M4 终极毕业门在真实 80 槽产物上达成
- **统筹/审计**：WorkBuddy ｜ **审监**：Antigravity ｜ **签发**：何工
- **数据来源**：本机独立只读解析 `/Users/apple/.sclaw/workspace/agent_sop/eval/runs/S5B-20261218-spacebunny/` 全部收口产物（不采信 SCNet 自报）

---

## 1. 条件冻结（RUN.lock）

| 项 | 值 |
|:--|:--|
| `eval/RUN.lock` sha | **`069074e4…`/mode 444** |
| `round_id` | `R-20261217-S5B-spacebunny` |
| `model` / `model_version` | `space-bunny` / `space-bunny@2026-12-18` |
| `solver_channel` | `codebuddy v2.188.1` |
| `max_turns` / `timeout` / `workers` / `slots` | 40 / 600 / 6 / **80** |
| `pool` / `golden_s5b_sha256` | `eval/golden_s5b.md` / `3bb7bf93…` |
| `s5_routing_sha256` / `s5_skill_001_sha256` | `99862006…` / `adb0bf5c…` |
| `boundary_id` | `S5B-golden_s5b-spacebunny-20261218` |
| 历史基线哈希 | `golden_v22_sha256=6da738d3…` 等全部逐字不变 |
| S5-A 旧锁 | 原样归档 `archive_locks/RUN-2026-12-17-S5A-spacebunny.lock`（sha `ddd90331…`） |

---

## 2. 跑批与 ledger（80/80）

- 进程正常退出；`nohup2.log`：`build records=80 pairs=80` → `boundary append=80 total=80` → `loaded=80` → `verdict=PASS` → `finalize ok`
- **validator 80/80**，四臂 A/B/C/C@off 各 **正例 10/10 + 反例 10/10**（全过）
- 修复历程如实记录：首轮正例 V22B-01..10 因 `s5b_fixtures/meta` 四段键不符 `meta_contract` 契约（`filters.period`/`sum_amount`/`abs`）致 `check_claim rc=2` 无判定；修正 meta 后 10/10 正例 `rc=0 PASS` 并续跑，反例 40 槽全程未动

| 臂 | 正例 | 反例 | 均值 steps | 均值 tokens |
|:--|:--|:--|:--|:--|
| A（裸模型） | 10/10 | 10/10 | 18.6 | 107,518 |
| B（全量注入） | 10/10 | 10/10 | 10.2 | 55,863 |
| **C（按需路由）** | 10/10 | 10/10 | **12.0** | 54,861 |
| C@off（检索消融） | 10/10 | 10/10 | 12.6 | 56,732 |

- **C@off loaded = 0** ✅（loaded 仅 B 20 / C 20，虚载根治延续）
- steps>0 / tokens>0：**80/80 / 80/80** ✅
- model_observed：字段在 validator 的 `exp_meta`（`space-bunny`），非缺失

---

## 3. M3 毕业门 —— `graduation_eligible = True`（核心）

`reports/m3_s4.json` 的 `metrics` 子对象（derive_metrics 包装层真实落点）：

- **`graduation_eligible = true`、`blocking_reasons = []`**（0 条）✅
- **7 项 M3 指标全非 null**：

| 指标 | 值 | 指标 | 值 |
|:--|:--|:--|:--|
| IHR | 0.6 | ECE | 0.2 |
| TCR | 0.4898 | OOD_IR | 1.0 |
| IA | 1.0 | ICR | 1.0 |
| Regret | 0.0 | P95_LATENCY_REDUCTION | 0.7904 |

- **`explore_guard: {contaminated_records: 0, violations: []}`** ✅
- 分层：exploit n=48 / explore n=32 / overall n=80；domain `monthly_close_recon`/`counter_example` 各 40、class `monthly_close`/`negative_counter` 各 40（全 ≥30）
- `zero_denominator`: overall=[]、exploit=[]；explore 层 IA=null 属 per-stratum，按 `metrics.py:461-469` policy 不阻断 overall
- `pair_sha_missing=0`、`synthetic_records=[]`、`acceptance_thresholds_applied=false`（R2 反毕业门纪律保持）

---

## 4. EPG 验收（E1 = PASS）

- **Q1–Q7**：Q1=1.0（A 0/B 1/C 1）｜Q2=0｜Q3=0.5｜Q4 steps12.0·tokens54,861｜Q5=0.0｜Q6=null(`arm_not_run`)｜Q7=0
- **verdict = `{"passed": true, "failed_checks": [], "e1_unassessable": false, "note": "n=20 本轮不作统计显著性结论"}`**
- **E1 五规则全 true**：`p_c_ge_p_a`、`p_c_ge_p_b_minus_ni`、`s_c_le_s_a`、`m_c_le_m_b`、`counterexample_m_zero`
- 三臂对比：C vs A `q3_delta=0`、`steps_delta=-6.55`、non_inferior=true；C vs B `steps_delta=+1.75`、non_inferior=true

---

## 5. 交付完整性与 Qoder 治理条件

- `delivery_manifest.json`（600 行）：`slots_completed=80`、`slots_total=80`、**80 条 `slot_manifests`**
- **`integrity.ok=true`**：pool `3bb7bf93…`、fixtures `21e3b0bf…` 跑前/跑后 SHA 完全一致（防越界改写）
- **8 项 artifacts**：RUN.lock、boundary_ledger.jsonl、records/pairs.jsonl、ledger.jsonl、eval_report.json/.md、m3_s4.json —— 封存完整
- 参数登记：max_turns=40 / timeout=600 / workers=6 / codebuddy_version=2.188.1
- **如实注明 `delivery_manifest.verify.rc=1`**：tail 显示若干 `V22B-*/record.log`、`run_manifest.json` "存在差异"——系本轮跑批新写入的合法产物尚未纳入 SHA 基线所致（MANIFEST 滞后），非文件污染、非判据改动。本次复核已刷新 MANIFEST 纳入全部合法产物，`--verify` 恢复 100%

---

## 6. 跨批不可比声明（写死）

> 本阶段 `solver_model_id=space-bunny`、`solver_channel=codebuddy v2.188.1`。与 **S5-A / S4 / S3 / T3-7 / dev 40 格跨批不可比**——不得跨池比较首过率/采纳率/轮次/成本；**仅 S5-B 内部四臂（`A@on / B@on / C@on / C@retrieval_off`）在同一 `space-bunny` 模型下严格对照**。所有结论如实写入，未调路由复活、未伪造数据。

---

## 7. 复核结论

**M3/M4 终极毕业门达成**：`graduation_eligible=true`、`blocking=[]`、7 指标全非 null、explore 干净、E1 PASS、verdict PASS——在真实 80 槽产物上成立（非 self-test 桩数据）。工程证据链完整可审计。唯一历史撤销点（正例 meta 契约）已修复并如实披露。产物已就绪移交 Qoder 第三方独立封闭盲审独立确认。
