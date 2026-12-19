Skipped invalid MCP server "fbs-connector": type: Invalid option: expected one of "stdio"|"sse"|"http"|"ws"|"streamable-http"
# S7-B 600 槽第三方独立封闭盲审终审报告

## 三项裁决

1. **工程与隔离审计：PASS**
2. **S7-B 600 槽实证与仪器审计：PASS**
3. **S7 里程碑最终裁决：CONDITIONAL_GRADUATED**

**一句话总结：** 磁盘级复核确认 S7-B 600/600 槽工程、隔离、哈希链、样本量与全部自报指标完全一致且无造假，唯一剩余阻塞项为 ICR 零分母（0/0，120 题中 C 与 B 119 同过、1 同败，真实分歧=0），报告对 `ICR=null`、`graduation_eligible=false`、`s7_gate_passed=false` 的披露完全诚实，但预注册 gate 因此未通过，故 S7 不能判 UNCONDITIONAL_GRADUATED，判 CONDITIONAL_GRADUATED，待 S8 预注册解决 ICR 可估性/零分母处置后转正。

**审计方式声明：** 本报告全部结论来自对磁盘实体的直接读取、哈希复核与独立重算（不采信任何自报结论）；全程只读，未创建、修改或删除任何文件；工作树中既有未跟踪占位文件未被触碰。

---

## 一、全量完整性与隔离红线（工程与隔离审计：PASS）

### 1.1 交付物与哈希链

- `delivery_manifest.json`（sha256 `42edee7b…`）：`slots_total=600`、`slots_completed=600`、`slot_manifests` 共 600 条、`artifacts` 共 13 项（13/13 项的磁盘 sha256 与清单逐一相符）、`rate_limit_429_count=0`、`effective_workers=1`、`delivery_verify_rc=0`、`s7_gate_passed=false`。
- 防伪/四重扫描（`delivery_manifest.scans`）：`always_true_scan=0`、`constant_field_scan=0`、`s1_conf_degenerate_scan=0`、`synthetic_scan=0`、`skipped=0`、`failed=0`，全零。
- `reports/integrity.json`：`before == after`，pool sha `40739cbc…`、fixtures tree sha `350890b4…`，`ok=true`。
- `reports/m3_s7.json`（sha `dc6b82ff…`）、`reports/s7_eval_report.json`（sha `564b94f5…`）均与 `s7_eval_report.json.a2a_audit.experience_head=ddf9ef2b…`、sqlite 链头一致。

### 1.2 600 槽完成度、ledger 与 lock

- `ledger.jsonl`（sha `70968545…`）：共 1320 行 = 600 `task_start` + 600 `validator` + 120 `loaded`；**1320/1320 行 `lock_sha256` 均为 `d72b89983eee43294a8fb9eb0efcf367bd0f74afa88a359b7f6b63a68dc6b92c`**，无任何异值。
- validator 结果分布：`rc0=597`、`rc1=3`、`rc2=0`；3 个 rc1 全部集中在 S6BC-07（B、C、C' 各 1）。
- 各臂 token 总量与步数（由 ledger 与 s7_eval_report 交叉核对一致）：

| 臂 | n | 通过/失败 | tokens | steps | runtime_loaded_slots |
|---|---:|---|---:|---:|---:|
| A（baseline 无技能） | 120 | 120/120 | 8,505,502 | 1700 | 0 |
| B（技能全量内联） | 120 | 119/120（S6BC-07 rc1） | 6,389,544 | 1259 | 0 |
| C（routing+技能检索） | 120 | 119/120（S6BC-07 rc1） | 6,175,667 | 1460 | 120（每域 30） |
| C@retrieval_off | 120 | 120/120 | 8,824,722 | 1723 | 0 |
| C'（neutral placeholder） | 120 | 119/120（S6BC-07 rc1） | 9,019,511 | 1783 | 0 |

- 600 份 `run_manifest.json` 全量核验：`exit_code=0` ×600、`timed_out=false` ×600、`isolation_ok=true` ×600、`escape_ok=true` ×600、`bounds_ok=true` ×600、`model=space-bunny` ×600、`parse_ok=true` ×600；无任何 `escapes`/`bounds_violations` 非空项。

### 1.3 锁与受保护原件未变

- `/Users/apple/Desktop/Agent直觉培养/A2A-VEC/S7_RUN.lock`：sha256 `d72b8998…`，包含 v3 `pre_registered_s7_gate`（min_samples 30、per_domain 30、per_class 30、`tcr_c_vs_b_gt=0.0`、`negative_migration_monthly_floor_pp=-2.0`、`m3_graduation_eligible_required=true`、`isolation_escape_bounds_zero_violation=true`、`scans_all_zero=true`）；锁内脚本/pool/fixtures/calibration 哈希与磁盘一致（`run_s7_unconditional.py` sha `5cdb7a5f…`、`s7_router_engine.py` `028e34c2…`、`fit_s7_calibration.py` `abe1de47…`）。
- 原 `/Users/apple/.sclaw/workspace/agent_sop/eval/RUN.lock`：sha256 `6d6ba36940aeb36dfa18bf33178659dc7fa5d0ace6d95b7bcce4c1652116a402`，mode `444`，与 S7_RUN.lock 中 `preserved` 记录一致，未被修改。
- 生产台账 `/Users/apple/.sclaw/workspace/agent_sop/logs/skill_events.jsonl`：sha256 `245d48b9c4b68b93f60bcce7afbcc500f9315bf4aaf07902d0c68bb356b5a671`，4 行 1333 字节，未变。
- `eval/golden_s6b.md`：sha256 `40739cbc…` 与 `pool_sha256` 一致。
- `git status --short` 仅既有未跟踪占位文件 `S7-B_SpaceBunny_600槽_Qoder第三方独立终审报告_20261219.md`（126 字节），无 tracked 改动。

### 1.4 隔离红线

- 600 槽全部 `sandbox-exec` + `/private/tmp/s7_iso_<uuid>` 隔离；`run_s7_unconditional.py:197-233` 的 sandbox profile 明确拒绝读写 `s6_fixtures`、`s6b_fixtures`、`eval/runs`、`golden_s6(.b).md`、技能目录，仅允许 iso tmp；`detect_cwd_escape` / `check_bounds` 对越界进行扫描，600 槽均 `isolation_ok/escape_ok/bounds_ok=true` 且越界/逃逸数组为空。
- 无 `GATE_SUMMARY*` / `s7_catalog*` / `meta.json` 残留文件（Glob 零命中）。

### 1.5 审计链（boundary / shadow / sqlite）

- `boundary_ledger.jsonl`（sha `5b07ee40…`）：120 行、120 个唯一 `request_id`；`boundary_id` 全为动态值 `S7-golden_s6b-20261219`（120/120），`boundary_version=v1`。抽样 S6BA-01：按 `run_s7_unconditional.py:1172-1180` 公式对 `pairs_source.jsonl` 规范化行重算 sha256 得 `1d592a03b553406fdcf6d3228f670a8feba28ff8cecf80961597c4e13f73f8b5`，与账本 `boundary_manifest_sha256` 完全一致；`source_sha256` 公式经代码核对，字段格式一致。
- `shadow_audit_log.jsonl`（sha `4ee3406d…`）：120 行；`EXPLOIT_S1_BYPASS=88`、`EXPLORE_SHADOW_S2=32`、`shadow_receipt` 非空 32；`actual_contradiction=true=0`、`lsh_caught=true=0`、`router_hits_count=1` ×120、`packet_status=ACTIVE` ×120、`packet_expired=false` ×120、`packet_state_eff=2`、`packet_conf_eff=0.85`、`r_lsh=16`；`hamming_distance` 分布：0 值 101 条，1–7 值 19 条（3×1、2×2、4×3、3×4、4×5、1×6、2×7；全部 ≤16，故 `lsh_caught=false` 与定义一致：`lsh_caught = hdist > r_lsh`）。样本中 32 条 explore 均带 `review.mode=AGREE_NO_MUTATION`、`conf_raised=false`、`s1_answer==s2_answer`。
- `experience_store.sqlite`（sha `9f1a905c…`，65536 字节）：schema `events(seq INTEGER PRIMARY KEY, body TEXT NOT NULL)`；共 120 条 seq 1..120 链式事件，seq 1 `prev_sha256` 为 64 个 0，逐条 `prev_sha256` 串接，seq 120 `entry_sha256=ddf9ef2bc1bc050cce762c64cc7b543d04ac0db8d449e380d7a34e49ffca542a` 与 `s7_eval_report.json.a2a_audit.experience_head` 完全一致；payload 记录 `s7_route_audit` 字段与 shadow log 一致。

### 1.6 S7-1 四项卫生清零实效

| 卫生项 | 磁盘证据 | 结论 |
|---|---|---|
| #1 B 臂悬空读 | 120/120 B 臂 manifest 含“已完整内联于当前提示中”且内联 3 份技能全文；B 臂 manifest 中 `skills/probation/` 命中 0；仅 120 份 C 臂 manifest 出现 `skills/probation/skill_00X`（每份 3 个路径 + 单步直达路由表）；ledger 120 条 `loaded` 全为 arm=C/retrieval_on、每槽 1 个技能文件（每域 30），B/A/C'/C@retrieval_off 的 `runtime_loaded_slots=0` | 清零生效 |
| #2 全臂零 meta.json | run 目录内 `meta.json` 文件 0 个；600 份 manifest 中 `meta.json` 引用 0 条（B 臂 prompt 明示“无外部技能目录”） | 清零生效 |
| #3 config_audit 零 rc2 | config_audit 五臂各 30/30 rc0（A/B/C/C'/C@retrieval_off），rc2=0；全部 600 槽 rc2=0 | 清零生效 |
| #4 动态 boundary_id | 120/120 `boundary_id=S7-golden_s6b-20261219` | 清零生效 |
| 附加：code_repair TCR 翻正 | 原始臂 per_domain_tcr `+0.131144`（C 1,445,392 vs B 1,663,558）；M3 `python_repair` 层 TCR `+0.124401`；对比 S6-B `-0.000302` | 翻正成立 |

---

## 二、S7-2 M3 仪器与诚实性核验（实证与仪器审计：PASS）

### 2.1 样本量与分层（全部满足 min_samples=30）

`m3_s7.json`（`record_schema=a2a_vec.eval_record/1`，`n_records=120`）：
- strata：`exploit n=88 / n_pairs=88`、`explore n=32 / n_pairs=32`、`overall n=120 / n_pairs=120`；
- `domain_strata` 4 域各 `n=30 / n_pairs=30`（code_repair、config_audit、cross_domain_ood、monthly_close_recon）；
- `class_strata` 4 类各 `n=30 / n_pairs=30`（python_repair、config_compliance、ood_mixed、monthly_close）；
- `config`：`ece_bins=10`、三层 `min_samples=30`、`strict_explore=true`、`synthetic=false`；`missing_measurements` 全 0、`pair_sha_missing=0`、`synthetic_records=[]`、`explore_guard.violations=[]`、`contaminated_records=0`。

### 2.2 指标逐项复核（报告值 vs 磁盘独立重算）

| 指标 | 报告值 | 独立复核 | 结论 |
|---|---:|---|---|
| ECE | 0.039994075 | 120 条 `s1_conf` 合计 `114.200711`，`s1_correct=false` 1 条 ⇒ `|119−114.200711|/120=0.039994075`（与公式 `sum_m |sum(correct−conf)|/n` 精确一致；所有 conf 落在 bin 9 `[0.9,1.0)`，属单 bin） | 一致 |
| IA | 0.988636363636 | 87/88（唯一失误为 S6BC-07，C 臂失败，属 bypass 记录） | 一致 |
| IHR | 0.733333333333 | 88/120 = 0.733333… | 一致 |
| OOD_IR | 1.0 | 15/15；运行期 OOD 混淆 `TP=15, TN=15, FP=0, FN=0` | 一致 |
| Regret | 0.0 | 0 条记录为 `s1_correct=false ∧ s2_correct=true`（唯一 `s1_correct=false` 的 S6BC-07 同时 `s2_correct=false`） | 一致 |
| ICR | null | `actual_contradiction=true` 0 条、`lsh_caught=true` 0 条 ⇒ 0/0；按零分母政策不插补、不伪造 | 一致 |
| raw C vs B TCR | 0.033472967710997836 | `1 − 6,175,667/6,389,544 = 0.03347297…`（s7_eval_report 明确 `tcr_formula="1-sum(tokens_C)/sum(tokens_B)"`）；ledger token 合计与 records 合计均一致 | 一致 |
| M3 overall TCR | −0.009614614126 | `1 − 6,450,977/6,389,544 = −0.00961461…`（records `tokens_hybrid` 合计 `6,450,977` 与磁盘合计精确一致；该值采用“routed hybrid”口径，见下方 2.4 差异披露） | 一致 |
| P95_LATENCY_REDUCTION | −0.309661010213 | 取自 M3 输出；正值=降、负值=升；仅 python_repair 为正 `+0.501300` | 已核 |
| C−A tokens | −2,329,835 | 四域全负：code_repair −893,081；config_audit −392,340；cross_domain_ood −899,374；monthly_close_recon −145,040（合计 −2,329,835 精确） | 一致 |

分域原始臂 TCR / M3 域层 TCR（用于交叉核对，两者口径差异见 2.4）：

| 域 | C vs B 原始 TCR | M3 域层 TCR | C tokens | B tokens |
|---|---:|---:|---:|---:|
| code_repair | +0.131144 | +0.124401 | 1,445,392 | 1,663,558 |
| config_audit | +0.064721 | +0.011348 | 1,419,590 | 1,517,825 |
| cross_domain_ood | +0.026032 | −0.054819 | 1,536,730 | 1,577,803 |
| monthly_close_recon | −0.088077 | −0.122127 | 1,773,955 | 1,630,358 |

### 2.3 Q5 / Q6（token 与步数降本）

- **Q5（C − C@retrieval_off）**：全局 pass_rate 0.991667 vs 1.0（Δ−0.008333，对应唯一 S6BC-07）；tokens 6,175,667 vs 8,824,722，**−2,649,055（−30.02%）**；steps 12.1667 vs 14.3583，**−15.26%**。四域 token 降幅全负（code_repair −29.03%、config_audit −19.73%、cross_domain_ood −41.96%、monthly_close_recon −25.21%），steps 降幅亦四域全负（−12.81%/−3.43%/−29.19%/−10.76%）。
- **Q6（C − C'）**：全局 pass_rate 0.991667 vs 0.991667（Δ0）；tokens 6,175,667 vs 9,019,511，**−2,843,844（−31.53%）**；steps 12.1667 vs 14.8583，**−18.12%**。四域 token 降幅全负（−22.14%/−41.13%/−45.96%/−7.03%）；steps 仅 monthly_close +8.45% 小幅回退，其余三域下降（−7.51%/−26.95%/−33.92%）。
- **C−A**（C 对比无技能 baseline）：−2,329,835 tokens，四域全降，且通过率仅差 1 题（C 119/120 vs A 120/120）。

### 2.4 必须披露的两项口径差异（独立审计发现，非造假）

1. **M3 TCR（routed hybrid）与 raw C vs B TCR 符号不同**：`run_s7_unconditional.py:849` 明确 `tokens_hybrid_routed = c_tokens if bypass else b_tokens`。因此 M3 的 `tokens_hybrid` 合计 = C 臂 88 条 exploit/bypass 记录 tokens + B 臂 32 条 explore 记录 tokens = 6,450,977，高于 B 总 tokens 6,389,544，得 M3 TCR = −0.96%。可精确分解：raw 总节省 213,877 tokens = 32 条 explore 记录中 C 比 B 便宜 275,310 − 88 条 exploit 记录中 C 比 B 贵 61,433。即：**“raw C vs B TCR=+3.35%”的节省全部来自 explore 子集（C 虽非 bypass 仍执行技能检索但总耗更低）；在 88 条 bypass/exploit 记录上，C 反而比 B 多耗 61,433 tokens**。两个数字各自按明确公式计算（s7_eval_report 标注 raw 公式，m3_s7 标注 routed hybrid；均未隐瞒另一方），但“TCR 翻正”的结论只对 raw 口径成立，S8 必须明确主要终点并改善 bypass 路径成本。另 monthly_close 域 raw TCR −8.81%（M3 域层 −12.21%），提示省 token 并非全域。
2. **“唯一阻塞项”产生的完整链路可复现**：120 题中 C 与 B 在 119 题同过、在 S6BC-07 同败（C rc1 45,573 tokens/10 steps；B rc1 47,803/10；C' rc1 119,004/16；A rc0 48,031；C@retrieval_off rc0 86,981/13）⇒ 记录 `s1_correct != s2_correct` 恒为 false ⇒ `actual_contradiction=0`；`lsh_caught` 亦全 0（hamming 最大 7 ≤ r_lsh 16）⇒ `ICR=0/0=null`。`m3_s7.json` 据实写 `ZERO_DENOMINATOR:overall:ICR`、`graduation_eligible=false`、`policy=R2_NO_GRADUATION_JUDGEMENT`、`acceptance_thresholds_applied=false`、`zero_denominator_policy="overall recomputed from pooled clean records; per-stratum None is not imputed and not propagated; only overall None blocks"`；`zero_denominator` 结构为 exploit:[ICR]、explore:[IA, ICR]、overall:[ICR]。`s7_eval_report.json` 与 `delivery_manifest.json` 如实写 `s7_gate_passed=false`，`failed_checks=["m3_graduation_eligible"]`，8 项预注册 gate 检查中其余 7 项（三层 min_samples、tcr_c_vs_b_gt、negative_migration_monthly_floor_pp（0.0 ≥ −2.0）、isolation、scans）全 true。**在 ICR 上既未插补 0/1，也未改阈值或改锁，属高标准的科研诚实行为。**

### 2.5 科研诚实性评价与仪器局限

- **诚实性：优秀。** M3 计算器不含验收阈值（`acceptance_thresholds_applied=false`，阈值只在预注册 gate 中使用 `acceptance_thresholds_applied_in_s7_gate=true`）；面对 ICR 零分母，直接输出 null 并阻断 graduation，没有用 0/1 填充，没有事后调整样本或阈值，且交付清单未掩盖 `s7_gate_passed=false`；`delivery_verify_rc=0` 仅代表扫描全零，不代表 gate 通过，二者定义与代码一致。
- **仪器局限（不改变对已报数据真实性的 PASS，但影响外推）：**
  1. **ICR 仪器未被真正“点亮”**：`actual_contradiction=(s1_correct != s2_correct)` 只在 C/B 结果对错分歧时计数；`shadow_auditor_contradict_anchor=simulated_anchor_per_shadow_audit_py_design`（报告自报）表明矛盾锚为模拟设计；本次 0 分歧 ⇒ ICR 不可估，不是“ICR=0 检测率”，而是“无分母、未实测”。
  2. **ECE 低信息量**：s1_conf 范围仅 `[0.949327, 0.953644]`，120 条全落在单一置信区间 bin 9；ECE≈0.04 只反映“119/120 正确 vs 平均信心 0.9517”，并非校准曲线丰富的证据；`s1_conf` 来自预校验启发式 `estimate_s1_conf`，且校准文件（sha `e43b836e…`）为全正例先验，信心聚类在 0.95 附近。
  3. **P95 延迟为负**：overall −0.3097（exploit −0.6355，explore 0.0），仅 python_repair +0.5013；当前优势应限定为 token/步数，不能宣称延迟收益。
  4. **19 条记录 hamming 1–7（≤16）**：产物 simhash 有差异但结果同为正确（或同错），均未触发 `lsh_caught`；与 `lsh_caught` 定义一致，也说明 ICR 度量的是对错分歧而非文本差异。
  5. **S6BC-07 异常模式（n=1）**：所有含技能提示的臂（B、C、C'）均 rc1，两个无技能臂（A、C@retrieval_off）均 rc0；仅 1 例，不能外推，但值得 S8 做案例级归因（技能提示或路由载荷在该题上可能引入负迁移），也解释了 C 通过率 119/120 低于 C@retrieval_off 120/120。

---

## 三、S7 里程碑最终裁决与 S8 建议

### 3.1 最终裁决：**CONDITIONAL_GRADUATED**

依据：
- 预注册 `S7_RUN.lock` v3 的 gate 要求 `m3_graduation_eligible_required=true`；磁盘 `m3_s7.json` 的 `graduation_eligible=false`（唯一 blocking reason `ZERO_DENOMINATOR:overall:ICR`），`s7_eval_report.json`/`delivery_manifest.json` 的 `s7_gate_passed=false` 与 `failed_checks=["m3_graduation_eligible"]` 形成完整闭环。严格预注册纪律下，**不能授予 UNCONDITIONAL_GRADUATED**；由于工程、隔离、完整样本、核心指标、降本与诚实性全部绿色，唯一失败是 ICR 零分母而非结果或造假，**也不应判 REJECTED**。故取中位裁决 **CONDITIONAL_GRADUATED**。
- 本裁决是“形式 gate 未通过”的忠实映射，不是对数据质量或诚实性的否定；ICR 零分母在 S7-2 中已被如实报告，审计给予其诚实性正面评价。

### 3.2 对 S8 的建议（按优先级）

1. **预注册 ICR 可估性方案（转正的前置条件）**：二选一并在 S8_RUN.lock v4 固化——(a) 加入预注册的“分歧探针/锚点”用例集（如已知 C 错 B 对的构造样本或校准过的 shadow 审核锚点，使 `actual_contradiction>0` 且达到最小分母），真实验证 ICR 分子分母；(b) 预注册零分母处置政策，明确 `ICR=null` 标为 `NOT_ESTIMABLE` 及 gate 处理规则（不可事后修改）。
2. **统一并预注册 TCR 主终点**：明确 raw arm-level 与 routed hybrid 两个口径的主次；在报告中并列展示并要求两者方向一致，或解释差异；针对 88 条 bypass/exploit 记录 C 多耗 61,433 tokens 做优化（缩短 routing/skill 提示、避免 C 的检索开销大于内联），并专项诊断 monthly_close 域 raw TCR −8.81%（S8 需翻正或预先设定可接受理由）。
3. **校准先验与置信度多样性**：`s7_calibration.json` 引入负例与更宽的先验分布，扩大 s1_conf 动态范围；报告各 bin 的计数与可靠性图；明确 `s1_conf` 为启发式估计而非模型真实概率。
4. **S6BC-07 案例级复盘**：分析为何 B/C/C' 全败而 A/C@retrieval_off 全过；检查技能/路由文本是否触发负迁移；在 S8 中增加同类回归用例；同时处理 Q6 monthly_close 步数 +8.45% 的小回退。
5. **如实标注延迟与阴影锚**：继续公开负向的 P95_LATENCY_REDUCTION；将 `shadow_auditor_contradict_anchor` 由模拟升级为真实检查器或保持明示限制，避免把 IHR/ICR 当已充分验证的仪器。
6. **保持预注册与只读红线流程**：新锁沿用哈希钉死脚本/pool/fixtures；继续保护原 `eval/RUN.lock`（444）与生产台账不被触碰；交付清单如实映射 gate 与扫描结果，不因“unconditional”轮次命名弱化 gate 结论。

---

**只读合规声明：** 本次审计未对 `/Users/apple/.sclaw/workspace/agent_sop/eval/runs/S7-B-20261219-unconditional/`、`A2A-VEC/`、`eval/`、`logs/` 或工作区任何文件执行写入/修改/删除操作；所有核验均为只读读取与哈希/独立重算。
