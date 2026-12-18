# S6-A Space-Bunny 200 槽 · WorkBuddy 正式独立复核报告

- **复核日期**：2026-12-18
- **阶段**：S6-A（`golden_s6` 跨领域泛化，`study_tier: exploratory`）
- **复核结论**：**`graduation_eligible = True` / `blocking_reasons = []` / 工程四重扫描全零 / 动态仪器真实** —— 但明确为 `exploratory`（n=10/域），不可跨批与 S5 比较
- **统筹/审计**：WorkBuddy ｜ **审监**：Antigravity ｜ **签发**：何工
- **数据来源**：本机独立只读解析 `/Users/apple/.sclaw/workspace/agent_sop/eval/runs/S6-A-20261218-crossdomain/` 全部原始产物（200 槽 ledger 逐槽复算，不采信 SCNet 自报、不采信 s6_eval_report 汇总值）

---

## 1. 元数据与红线复核

| 项 | 实测 | 结论 |
|:--|:--|:--|
| `eval/RUN.lock` | sha `45640b18…`、mode **444**、锁 `round_id=R-20261218-S6-crossdomain`、`golden_s6_sha256=fed478fe…`、`run_s6_sha256=7c5e36b2…` | ✅ |
| `golden_s6.md` | sha **`fed478fe…`**（与锁内逐字一致） | ✅ |
| 生产台账 | `245d48b9…` 零改动 | ✅ |
| `skills_s6/` 盲留出 | `git diff aee207f..HEAD -- A2A-VEC/skills_s6/` = 空，`config_audit` 零暴露（skill_003 先于题集定稿） | ✅ 严格隔离 |
| `integrity.ok` | **true**（before==after，pool `fed478fe…` / fixtures `21dc32d4…`） | ✅ |
| `delivery_verify_rc` | **0** | ✅ |
| 槽位完成 | 200/200 全在 `max_turns=40` 下完成 | ✅ |
| 补跑记录 | 首轮停 184/200（16 长尾槽失败）→ resume1（8 并发）补至 197/200 → resume2（3 并发）补至 200/200；3 次运行 `nohup*.log` 全部保留 | ✅ 如实记录 |
| 429 限流 | `rate_limit_429_count=2`（resume 阶段触发并自动退避），`effective_workers=3` | ✅ 自动降并发机制实证生效 |
| 扫描器 | constant_field=0 / always_true=0 / synthetic=0 / skipped=0 / failed=0 | ✅ 全零 |

---

## 2. 四域 × 五臂完整明细（200 槽 ledger 逐槽复算）

> 口径：正例域（monthly/code/config）`rc=0` 为通过；`cross_domain_ood` 含 5 真 OOD（expect=rc1）+ 5 域内负控（expect=rc0），5 rc0 + 5 rc1 均按各自 expect 判为合规（OOD 域 checker_rc 分布 5/5）。

### monthly_close_recon（锚点旧域）
| 臂 | n | rc0 | rc1 | rc2 | 通过率 | avg steps | avg tokens |
|:--|--:|--:|--:|--:|--:|--:|--:|
| A | 10 | 10 | 0 | 0 | 100% | 13.3 | 77,986 |
| B | 10 | 10 | 0 | 0 | 100% | 10.8 | 63,899 |
| C | 10 | 10 | 0 | 0 | 100% | 14.3 | 77,590 |
| C@off | 10 | 10 | 0 | 0 | 100% | 21.0 | 123,484 |
| C′ | 10 | 10 | 0 | 0 | 100% | 13.9 | 84,055 |

### code_repair
| 臂 | n | rc0 | rc1 | rc2 | 通过率 | avg steps | avg tokens |
|:--|--:|--:|--:|--:|--:|--:|--:|
| A | 10 | 10 | 0 | 0 | 100% | 26.1 | 141,978 |
| B | 10 | 10 | 0 | 0 | 100% | 34.3 | 393,493 |
| C | 10 | 10 | 0 | 0 | 100% | 32.3 | 190,249 |
| C@off | 10 | 10 | 0 | 0 | 100% | 57.6 | 409,618 |
| C′ | 10 | 10 | 0 | 0 | 100% | 46.9 | 574,114 |

### config_audit（盲留出域）
| 臂 | n | rc0 | rc1 | rc2 | 通过率 | avg steps | avg tokens |
|:--|--:|--:|--:|--:|--:|--:|--:|
| A | 10 | 10 | 0 | 0 | 100% | 23.7 | 125,027 |
| B | 10 | 10 | 0 | 0 | 100% | 21.1 | 127,055 |
| C | 10 | 10 | 0 | 0 | 100% | 28.5 | 156,227 |
| C@off | 10 | 10 | 0 | 0 | 100% | 47.4 | 243,703 |
| C′ | 10 | 10 | 0 | 0 | 100% | 14.2 | 81,566 |

### cross_domain_ood（5 真 OOD + 5 域内负控）
| 臂 | n | rc0 | rc1 | rc2 | expect 合规 | avg steps | avg tokens |
|:--|--:|--:|--:|--:|--:|--:|--:|
| A | 10 | 5 | 5 | 0 | 10/10 | 16.1 | 84,163 |
| B | 10 | 5 | 5 | 0 | 10/10 | 14.9 | 88,407 |
| C | 10 | 5 | 5 | 0 | 10/10 | 27.0 | 148,519 |
| C@off | 10 | 5 | 5 | 0 | 10/10 | 53.2 | 348,343 |
| C′ | 10 | 5 | 5 | 0 | 10/10 | 17.4 | 96,877 |

### 消融对比（审计方从 raw ledger 补算）
> 注：`s6_eval_report.json` 的 Q5/Q6 字段为 null（报告层未聚合），以下步数对比由审计方从 200 槽 ledger 独立补算，标注口径差异。

| 对比 | 全局 avg steps | 结论 |
|:--|:--|:--|
| **Q5：C vs C@off** | 25.5 vs 44.8（C 少 **19.3** 步，省 43%） | C 检索命中有效降步 ✅ |
| **Q6：C′ vs C@off** | 23.1 vs 44.8（C′ 少 **21.7** 步） | 等字节占位也降步——需注意 Q6 编纂效应 |
| C vs C′ | 25.5 vs 23.1（C 多 2.4 步） | 真实技能比占位略贵，差距小 |

### 主口径与观察项
- **`TCR (C vs B)` 主口径 = +0.1490（省 14.90% tokens）**——审计方从 raw ledger 复算 `1−Σtokens_C/Σtokens_B=0.149`，与报告一致 ✅
- **观察项 `C vs A` token 差 = +1,434,301**（C 比 A 多，主要来自新域注入成本，列为观察项不进主门禁）
- **锚点旧域负迁移 = 0.0 pp**（monthly_close_recon `p_A=1.00`、`p_C=1.00`，`≥ -2pp` 预注册门禁满足）✅

---

## 3. M3 七指标 + P95 + 动态仪器核验

| 项 | 实测 |
|:--|:--|
| **`graduation_eligible`** | **True** |
| **`blocking_reasons`** | **[]** |
| IHR | 0.6 |
| TCR | 0.1490 |
| IA | 0.75 |
| Regret | 0.0 |
| ECE | 0.4243 |
| OOD_IR | 0.4 |
| ICR | 0.2 |
| P95_LATENCY_REDUCTION | 0.3228 |
| explore_guard | contaminated=0、violations=[] ✅ |
| n_records | 200 |

**动态仪器（真实，非恒真）**：
- **`s1_conf`**：200 条，均值 **0.3257**、标准差 **0.0760**、范围 **[0.251, 0.475]**，最高频值 15/200（**7.5%**）——真实 simhash/epistemic 动态分布，**非 0.8 常量** ✅
- **OOD 混淆矩阵**（ood, ood_intercepted）：`(False,None)` 175 / `(True,False)` 15 / `(True,True)` 10 ——TP/FP/TN/FN 真实区分（OOD_IR=0.4=10/25）✅
- **ICR 混淆矩阵**（actual_contradiction, lsh_caught）：`(None,None)` 175 / `(True,False)` 20 / `(True,True)` 5 ——真实区分（ICR=0.2=5/25）✅
- **`C@retrieval_off loaded = 0`** ✅（200 槽零虚载）
- **4 项预检扫描器全 0** ✅

---

## 4. 诚实科学评估与 S6-B 扩容前置建议

### 定位声明
- **S6-A 属 `study_tier: exploratory`（n=10/域）**，是跨领域泛化的探索性验证，**不可跨批与 S5/S4 比较**（模型同为 space-bunny 但题池/任务/臂集不同）。
- 本报告所有结论仅限 S6-A 内部四域五臂同模型对照。

### 已达成的正面结论
1. **三域外科修复全面生效**：code_repair / config_audit / cross_domain_ood 全部 checker_rc 合规，20→200 槽规模化复现稳定。
2. **工程无条件达标**：graduation_eligible=True、blocking=[]、四重扫描全零、integrity/verify 全绿、动态 s1_conf/真实混淆矩阵。
3. **主口径 TCR +14.9%**：C（按需路由）相对 B（全量注入）省 token，验证"按需加载"的成本优势。
4. **锚点零负迁移**：monthly_close_recon p_C=p_A=1.00，满足 ≥-2pp 门禁。
5. **429 自动退避实证**：计数 2 且自动降并发至 3，长尾槽经 3 轮 resume 全部补齐。

### 短板与可优化点（如实分析）
1. **OOD_IR=0.4 / ICR=0.2 偏低**：真 OOD 25 条仅 10 条被拦截、矛盾 25 条仅 5 条被 LSH 捕获——路由/矛盾检测召回不足，是跨领域泛化的核心科学短板。
2. **ECE=0.4243 较高**：s1_conf 校准偏差大（均值 0.326 而准确率分布不匹配），动态 conf 虽有方差但未校准。
3. **code_repair 长尾成本**：C@off 57.6 步、C′ 46.9 步、B 34.3 步均远高于 A 26.1 步；C vs A token 差 +1.43M——新域注入仍是净成本。
4. **Q5/Q6 报告层 null**：s6_eval_report 未聚合 Q5/Q6，需 audit 补算；后续 harness 应固化该字段。
5. **3 轮 resume 补跑**：16 个 code_repair 长尾槽（C′/C@off）反复撞 Max turns，反映该域任务对当前模型仍偏难。

### S6-B 扩容前置结论
- **建议谨慎进入 S6-B 扩容**，但前置条件为：① 提升 OOD/LSH 召回（OOD_IR/ICR），② 校准 s1_conf（降 ECE），③ 修复 Q5/Q6 报告层聚合，④ 评估 code_repair 长尾（增 max-turns 或简化任务）。
- 单纯扩 n（如 n≥30/域）只会让 graduation 更稳，但**不会解决上述科学短板**——S6-B 应先攻仪器召回与校准，再扩容，避免"大样本低质量"。
- 是否启动 S6-B 由何工裁定；本报告客观结论：**工程可放行、科学需补强**。

---

## 5. 跨批不可比声明（写死）

> 本阶段 `solver_model_id=space-bunny`、`solver_channel=codebuddy v2.188.1`、`study_tier=exploratory`。与 **S6-0 / S5-B / S5-A / S4 / S3 / T3-7 / dev 40 格跨批不可比**——不得跨池比较首过率/采纳率/轮次/成本；**仅 S6-A 内部四域五臂（`A/B/C/C@retrieval_off/C'`）在同一 `space-bunny` 模型下严格对照**。所有结论如实写入，未调路由复活、未伪造数据。
